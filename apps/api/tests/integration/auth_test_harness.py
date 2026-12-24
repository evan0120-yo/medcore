import os
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import cast
from uuid import UUID, uuid4

from fastapi import FastAPI
from redis.asyncio import Redis
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from medhub_api.common.config import Settings
from medhub_api.common.db.engine import create_db_engine, create_session_factory
from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.app_env import AppEnv
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.locale import Locale
from medhub_api.common.security.credential_hasher import CredentialHasher
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.main import create_app
from medhub_api.modules.audit.dependencies import get_audit_repository
from medhub_api.modules.audit.enums.audit_event_type import (
    OWNER_ONLY_AUDIT_EVENT_TYPES,
    AuditActorScope,
    AuditEventType,
)
from medhub_api.modules.audit.models.audit_log_model import AuditLogModel
from medhub_api.modules.audit.repositories.audit_repository import AuditRepository
from medhub_api.modules.clinic.dependencies import get_clinic_repository
from medhub_api.modules.clinic.models.clinic_model import ClinicModel
from medhub_api.modules.clinic.repositories.clinic_repository import ClinicRepository
from medhub_api.modules.staff.dependencies import (
    get_user_credential_repository,
    get_user_repository,
    get_user_role_repository,
)
from medhub_api.modules.staff.enums.credential_type import CredentialType
from medhub_api.modules.staff.models.user_credential_model import UserCredentialModel
from medhub_api.modules.staff.models.user_model import UserModel
from medhub_api.modules.staff.models.user_role_model import UserRoleModel
from medhub_api.modules.staff.repositories.user_credential_repository import (
    UserCredentialRepository,
)
from medhub_api.modules.staff.repositories.user_repository import UserRepository
from medhub_api.modules.staff.repositories.user_role_repository import UserRoleRepository
from medhub_api.modules.staff.services.queries.staff_query_service import normalize_email

CSRF_HEADERS = {"X-Requested-With": "MedHub"}


class InMemoryPipeline:
    """模擬 Redis Pipeline 批次操作，支援與真實 Redis 相同之 Session 寫讀刪與全撤銷語意。"""

    def __init__(self, redis_store: "InMemoryAsyncRedis") -> None:
        self._store = redis_store
        self._ops: list[tuple[str, tuple[object, ...]]] = []

    async def __aenter__(self) -> "InMemoryPipeline":
        return self

    async def __aexit__(self, *_args: object) -> None:
        return None

    def set(self, key: str, value: str, ex: int | None = None) -> "InMemoryPipeline":
        self._ops.append(("set", (key, value, ex)))
        return self

    def sadd(self, key: str, *values: str) -> "InMemoryPipeline":
        self._ops.append(("sadd", (key, values)))
        return self

    def srem(self, key: str, *values: str) -> "InMemoryPipeline":
        self._ops.append(("srem", (key, values)))
        return self

    def expire(self, key: str, ttl: int) -> "InMemoryPipeline":
        self._ops.append(("expire", (key, ttl)))
        return self

    def delete(self, *keys: str) -> "InMemoryPipeline":
        self._ops.append(("delete", keys))
        return self

    async def execute(self) -> list[object]:
        results: list[object] = []
        for op_name, args in self._ops:
            if op_name == "set":
                key, value, _ex = args
                self._store.kv[str(key)] = str(value)
                results.append(True)
            elif op_name == "sadd":
                key, values = args
                target = self._store.sets.setdefault(str(key), set())
                for val in cast(tuple[str, ...], values):
                    target.add(val)
                results.append(len(target))
            elif op_name == "srem":
                key, values = args
                target = self._store.sets.get(str(key), set())
                for val in cast(tuple[str, ...], values):
                    target.discard(val)
                results.append(1)
            elif op_name == "expire":
                results.append(True)
            elif op_name == "delete":
                deleted = 0
                for key in args:
                    key_str = str(key)
                    if key_str in self._store.kv:
                        del self._store.kv[key_str]
                        deleted += 1
                    if key_str in self._store.sets:
                        del self._store.sets[key_str]
                        deleted += 1
                results.append(deleted)
        self._ops.clear()
        return results


class InMemoryAsyncRedis:
    """免外部容器時供 FastAPI 整合測試使用之 Async Redis 替身。"""

    def __init__(self) -> None:
        self.kv: dict[str, str] = {}
        self.sets: dict[str, set[str]] = {}

    async def ping(self) -> bool:
        return True

    async def get(self, key: str) -> str | None:
        return self.kv.get(key)

    async def delete(self, *keys: str) -> int:
        deleted = 0
        for key in keys:
            if key in self.kv:
                del self.kv[key]
                deleted += 1
            if key in self.sets:
                del self.sets[key]
                deleted += 1
        return deleted

    async def smembers(self, key: str) -> set[str]:
        return set(self.sets.get(key, set()))

    def pipeline(self, transaction: bool = True) -> InMemoryPipeline:
        _ = transaction
        return InMemoryPipeline(self)

    async def aclose(self) -> None:
        return None


@dataclass
class InMemoryDbState:
    clinics: list[ClinicModel] = field(default_factory=list[ClinicModel])
    users: list[UserModel] = field(default_factory=list[UserModel])
    user_roles: list[UserRoleModel] = field(default_factory=list[UserRoleModel])
    user_credentials: list[UserCredentialModel] = field(default_factory=list[UserCredentialModel])
    audit_logs: list[AuditLogModel] = field(default_factory=list[AuditLogModel])


class _DummySession:
    async def flush(self) -> None:
        return None


class _InMemoryUnitOfWork(UnitOfWork):
    def __init__(self) -> None:
        pass

    @asynccontextmanager
    async def transaction(
        self,
        *,
        clinic_id: UUID | None = None,
        existing_session: AsyncSession | None = None,
    ) -> AsyncGenerator[AsyncSession, None]:
        _ = clinic_id
        yield existing_session or cast(AsyncSession, _DummySession())

    @asynccontextmanager
    async def read_session(
        self,
        *,
        clinic_id: UUID | None = None,
    ) -> AsyncGenerator[AsyncSession, None]:
        _ = clinic_id
        yield cast(AsyncSession, _DummySession())


class _InMemoryClinicRepository(ClinicRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def get_default_clinic(self, session: AsyncSession) -> ClinicModel | None:
        _ = session
        return self._state.clinics[0] if self._state.clinics else None

    async def get_by_id(self, session: AsyncSession, clinic_id: UUID) -> ClinicModel | None:
        _ = session
        for clinic in self._state.clinics:
            if clinic.id == clinic_id:
                return clinic
        return None

    async def create(
        self,
        session: AsyncSession,
        *,
        name: str,
        default_locale: str,
        address: str = "",
        phone: str = "",
        allow_password_login: bool = True,
        allow_badge_login: bool = True,
    ) -> ClinicModel:
        _ = session
        now = datetime.now(UTC)
        clinic = ClinicModel(
            id=uuid4(),
            name=name,
            address=address,
            phone=phone,
            default_locale=default_locale,
            allow_password_login=allow_password_login,
            allow_badge_login=allow_badge_login,
            created_at=now,
            updated_at=now,
        )
        self._state.clinics.append(clinic)
        return clinic


class _InMemoryUserRepository(UserRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def get_by_id(self, session: AsyncSession, user_id: UUID) -> UserModel | None:
        _ = session
        return next((u for u in self._state.users if u.id == user_id), None)

    async def get_by_clinic_and_email(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized_email: str,
    ) -> UserModel | None:
        _ = session
        return next(
            (
                u
                for u in self._state.users
                if u.account_scope == AccountScope.CLINIC.value
                and u.clinic_id == clinic_id
                and u.email == normalized_email
            ),
            None,
        )

    async def get_platform_by_email(
        self,
        session: AsyncSession,
        *,
        normalized_email: str,
    ) -> UserModel | None:
        _ = session
        return next(
            (
                u
                for u in self._state.users
                if u.account_scope == AccountScope.PLATFORM.value and u.email == normalized_email
            ),
            None,
        )

    async def has_any_platform_admin(self, session: AsyncSession) -> bool:
        _ = session
        return any(u.account_scope == AccountScope.PLATFORM.value for u in self._state.users)

    async def list_clinic_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[UserModel]:
        _ = session
        owner_ids = {
            r.user_id for r in self._state.user_roles if r.role == ClinicRole.CLINIC_OWNER.value
        }
        return [
            u
            for u in self._state.users
            if u.account_scope == AccountScope.CLINIC.value
            and u.clinic_id == clinic_id
            and u.id in owner_ids
        ]

    async def create(
        self,
        session: AsyncSession,
        *,
        account_scope: AccountScope,
        clinic_id: UUID | None,
        normalized_email: str,
        display_name: str,
        password_hash: str | None,
        must_change_password: bool = False,
        preferred_locale: str | None = None,
        is_active: bool = True,
    ) -> UserModel:
        _ = session
        now = datetime.now(UTC)
        user = UserModel(
            id=uuid4(),
            account_scope=account_scope.value,
            clinic_id=clinic_id,
            email=normalized_email,
            display_name=display_name,
            password_hash=password_hash,
            must_change_password=must_change_password,
            password_rescue_expires_at=None,
            preferred_locale=preferred_locale,
            is_active=is_active,
            created_at=now,
            updated_at=now,
        )
        self._state.users.append(user)
        return user

    async def update_password(
        self,
        session: AsyncSession,
        *,
        user: UserModel,
        password_hash: str,
        must_change_password: bool,
        password_rescue_expires_at: datetime | None = None,
        update_rescue_expiry: bool = False,
    ) -> UserModel:
        _ = session
        user.password_hash = password_hash
        user.must_change_password = must_change_password
        if update_rescue_expiry:
            user.password_rescue_expires_at = password_rescue_expires_at
        user.updated_at = datetime.now(UTC)
        return user

    async def update_preferred_locale(
        self,
        session: AsyncSession,
        *,
        user: UserModel,
        preferred_locale: str,
    ) -> UserModel:
        _ = session
        user.preferred_locale = preferred_locale
        user.updated_at = datetime.now(UTC)
        return user


class _InMemoryUserRoleRepository(UserRoleRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def list_roles_by_user_id(
        self,
        session: AsyncSession,
        user_id: UUID,
    ) -> list[ClinicRole]:
        _ = session
        return [ClinicRole(r.role) for r in self._state.user_roles if r.user_id == user_id]

    async def add_roles(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        roles: Sequence[ClinicRole],
    ) -> list[UserRoleModel]:
        _ = session
        now = datetime.now(UTC)
        created: list[UserRoleModel] = []
        for role in roles:
            rec = UserRoleModel(id=uuid4(), user_id=user_id, role=role.value, created_at=now)
            self._state.user_roles.append(rec)
            created.append(rec)
        return created


class _InMemoryUserCredentialRepository(UserCredentialRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def find_by_clinic_type_and_hash(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        credential_type: CredentialType,
        credential_hash: str,
    ) -> UserCredentialModel | None:
        _ = session
        return next(
            (
                c
                for c in self._state.user_credentials
                if c.clinic_id == clinic_id
                and c.credential_type == credential_type.value
                and c.credential_hash == credential_hash
            ),
            None,
        )

    async def find_latest_badge_for_user(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        credential_type: CredentialType = CredentialType.STAFF_BADGE,
    ) -> UserCredentialModel | None:
        _ = session
        matches = [
            c
            for c in self._state.user_credentials
            if c.user_id == user_id and c.credential_type == credential_type.value
        ]
        if not matches:
            return None
        return sorted(matches, key=lambda item: item.created_at, reverse=True)[0]

    async def list_badges_for_users(
        self,
        session: AsyncSession,
        *,
        user_ids: Sequence[UUID],
        credential_type: CredentialType = CredentialType.STAFF_BADGE,
    ) -> dict[UUID, UserCredentialModel]:
        _ = session
        result: dict[UUID, UserCredentialModel] = {}
        for uid in user_ids:
            latest = await self.find_latest_badge_for_user(
                session, user_id=uid, credential_type=credential_type
            )
            if latest is not None:
                result[uid] = latest
        return result


class _InMemoryAuditRepository(AuditRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def insert(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID | None,
        actor_user_id: UUID | None,
        actor_scope: AuditActorScope,
        actor_name_snapshot: str | None,
        event_type: AuditEventType,
        target_type: str | None,
        target_id: UUID | None,
        target_is_clinic_owner: bool,
        before_data: dict[str, object] | None,
        after_data: dict[str, object] | None,
        metadata: dict[str, object],
        trace_id: str,
    ) -> AuditLogModel:
        _ = session
        record = AuditLogModel(
            id=uuid4(),
            clinic_id=clinic_id,
            actor_user_id=actor_user_id,
            actor_scope=actor_scope.value,
            actor_name_snapshot=actor_name_snapshot,
            event_type=event_type.value,
            target_type=target_type,
            target_id=target_id,
            target_is_clinic_owner=target_is_clinic_owner,
            before_data=before_data,
            after_data=after_data,
            metadata_json=metadata,
            trace_id=trace_id,
            created_at=datetime.now(UTC),
        )
        self._state.audit_logs.append(record)
        return record

    async def list_paginated(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        include_platform_and_owner_events: bool,
        from_at: datetime | None = None,
        to_at: datetime | None = None,
        actor_user_id: UUID | None = None,
        event_type: AuditEventType | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[AuditLogModel], int]:
        _ = session
        filtered = [log for log in self._state.audit_logs if log.clinic_id == clinic_id]
        if not include_platform_and_owner_events:
            filtered = [
                log
                for log in filtered
                if log.actor_scope != AuditActorScope.PLATFORM.value
                and not log.target_is_clinic_owner
                and log.event_type not in OWNER_ONLY_AUDIT_EVENT_TYPES
            ]
        if from_at is not None:
            filtered = [log for log in filtered if log.created_at >= from_at]
        if to_at is not None:
            filtered = [log for log in filtered if log.created_at <= to_at]
        if actor_user_id is not None:
            filtered = [log for log in filtered if log.actor_user_id == actor_user_id]
        if event_type is not None:
            filtered = [log for log in filtered if log.event_type == event_type.value]

        filtered.sort(key=lambda item: item.created_at, reverse=True)
        total = len(filtered)
        start = (page - 1) * page_size
        return filtered[start : start + page_size], total


class AuthIntegrationHarness:
    """整合測試輔助工具：預設免外部容器獨立運行，設 MEDHUB_TEST_DATABASE_URL 時直接打真實 PG+Redis。"""

    def __init__(
        self,
        *,
        app: FastAPI,
        settings: Settings,
        clinic_id: UUID,
        platform_email: str,
        platform_password: str,
        is_real_db: bool,
        uow: UnitOfWork,
        redis_client: Redis,
        memory_state: InMemoryDbState | None = None,
        engine: AsyncEngine | None = None,
    ) -> None:
        self.app = app
        self.settings = settings
        self.clinic_id = clinic_id
        self.platform_email = platform_email
        self.platform_password = platform_password
        self.is_real_db = is_real_db
        self._uow = uow
        self._redis = redis_client
        self._memory_state = memory_state
        self._engine = engine
        self._password_hasher = PasswordHasher()
        self._credential_hasher = CredentialHasher(secret=settings.credential_hash_secret)

    async def set_clinic_login_policy(
        self,
        *,
        allow_password_login: bool | None = None,
        allow_badge_login: bool | None = None,
    ) -> None:
        if not self.is_real_db and self._memory_state is not None:
            clinic = self._memory_state.clinics[0]
            if allow_password_login is not None:
                clinic.allow_password_login = allow_password_login
            if allow_badge_login is not None:
                clinic.allow_badge_login = allow_badge_login
            return

        values: dict[str, object] = {}
        if allow_password_login is not None:
            values["allow_password_login"] = allow_password_login
        if allow_badge_login is not None:
            values["allow_badge_login"] = allow_badge_login
        async with self._uow.transaction() as session:
            await session.execute(
                update(ClinicModel).where(ClinicModel.id == self.clinic_id).values(**values)
            )

    async def create_clinic_staff(
        self,
        *,
        email: str,
        display_name: str,
        roles: Sequence[ClinicRole],
        password: str | None = None,
        must_change_password: bool = False,
        is_active: bool = True,
        badge_code: str | None = None,
    ) -> UUID:
        password_hash = (
            await self._password_hasher.hash_password(password) if password is not None else None
        )
        normalized = normalize_email(email)

        if not self.is_real_db and self._memory_state is not None:
            user_repo = _InMemoryUserRepository(self._memory_state)
            role_repo = _InMemoryUserRoleRepository(self._memory_state)
            async with self._uow.transaction() as session:
                user = await user_repo.create(
                    session,
                    account_scope=AccountScope.CLINIC,
                    clinic_id=self.clinic_id,
                    normalized_email=normalized,
                    display_name=display_name,
                    password_hash=password_hash,
                    must_change_password=must_change_password,
                    is_active=is_active,
                )
                await role_repo.add_roles(session, user_id=user.id, roles=roles)
            if badge_code is not None:
                self._memory_state.user_credentials.append(
                    UserCredentialModel(
                        id=uuid4(),
                        clinic_id=self.clinic_id,
                        user_id=user.id,
                        credential_type=CredentialType.STAFF_BADGE.value,
                        credential_hash=self._credential_hasher.hash_code(badge_code),
                        display_hint=self._credential_hasher.build_display_hint(badge_code),
                        created_at=datetime.now(UTC),
                    )
                )
            return user.id

        user_repo = UserRepository()
        role_repo = UserRoleRepository()
        async with self._uow.transaction() as session:
            user = await user_repo.create(
                session,
                account_scope=AccountScope.CLINIC,
                clinic_id=self.clinic_id,
                normalized_email=normalized,
                display_name=display_name,
                password_hash=password_hash,
                must_change_password=must_change_password,
                is_active=is_active,
            )
            await role_repo.add_roles(session, user_id=user.id, roles=roles)
            if badge_code is not None:
                session.add(
                    UserCredentialModel(
                        clinic_id=self.clinic_id,
                        user_id=user.id,
                        credential_type=CredentialType.STAFF_BADGE.value,
                        credential_hash=self._credential_hasher.hash_code(badge_code),
                        display_hint=self._credential_hasher.build_display_hint(badge_code),
                    )
                )
            return user.id

    async def set_user_active(self, user_id: UUID, is_active: bool) -> None:
        if not self.is_real_db and self._memory_state is not None:
            for u in self._memory_state.users:
                if u.id == user_id:
                    u.is_active = is_active
            return

        async with self._uow.transaction() as session:
            await session.execute(
                update(UserModel).where(UserModel.id == user_id).values(is_active=is_active)
            )

    async def set_user_rescue_expiry(self, user_id: UUID, expires_at: datetime | None) -> None:
        if not self.is_real_db and self._memory_state is not None:
            for u in self._memory_state.users:
                if u.id == user_id:
                    u.password_rescue_expires_at = expires_at
            return

        async with self._uow.transaction() as session:
            await session.execute(
                update(UserModel)
                .where(UserModel.id == user_id)
                .values(password_rescue_expires_at=expires_at)
            )

    async def close(self) -> None:
        if self.is_real_db:
            await self._redis.aclose()
            if self._engine is not None:
                await self._engine.dispose()


async def create_auth_integration_harness() -> AuthIntegrationHarness:
    """建立獨立整合測試環境；偵測到 MEDHUB_TEST_DATABASE_URL 時直接連真實 PostgreSQL + Redis。"""
    real_db_url = os.environ.get("MEDHUB_TEST_DATABASE_URL")
    real_redis_url = os.environ.get("MEDHUB_TEST_REDIS_URL")
    platform_email = "platform@medhub.local"
    platform_password = "PlatformSecret123!"
    hmac_secret = "test-integration-credential-hmac-secret-32bytes"

    if real_db_url and real_redis_url:
        from sqlalchemy import text

        from medhub_api.common.redis.client import create_redis_client
        from medhub_api.scripts.bootstrap_platform import run_bootstrap_platform

        settings = Settings(
            app_env=AppEnv.TEST,
            database_url=real_db_url,
            redis_url=real_redis_url,
            cookie_secure=False,
            credential_hash_secret=hmac_secret,
            bootstrap_platform_admin_email=platform_email,
            bootstrap_platform_admin_password=platform_password,
            bootstrap_platform_admin_name="Platform Admin",
            bootstrap_default_clinic_name="MedHub Test Clinic",
            bootstrap_default_clinic_locale=Locale.ZH_TW,
        )
        engine = create_db_engine(settings.database_url)
        redis_client = create_redis_client(settings.redis_url)

        # 清空測試資料表與 Redis，並透過真實 bootstrap_platform 冪等初始化
        async with engine.begin() as conn:
            await conn.execute(
                text(
                    "TRUNCATE TABLE audit_logs, user_credentials, user_roles, users, clinics RESTART IDENTITY CASCADE"
                )
            )
        await redis_client.flushdb()  # pyright: ignore[reportUnknownMemberType]
        await run_bootstrap_platform(settings=settings)

        session_factory = create_session_factory(engine)
        uow = UnitOfWork(session_factory)
        clinic_repo = ClinicRepository()
        async with uow.read_session() as session:
            clinic = await clinic_repo.get_default_clinic(session)
            assert clinic is not None
            clinic_id = clinic.id

        app = create_app(settings=settings)
        app.state.settings = settings
        app.state.uow = uow
        app.state.redis = redis_client

        return AuthIntegrationHarness(
            app=app,
            settings=settings,
            clinic_id=clinic_id,
            platform_email=platform_email,
            platform_password=platform_password,
            is_real_db=True,
            uow=uow,
            redis_client=redis_client,
            engine=engine,
        )

    # 預設免外部容器模式：共用完整 FastAPI 管線、UseCases、Services 與記憶體 Repository/Redis
    settings = Settings(
        app_env=AppEnv.TEST,
        cookie_secure=False,
        credential_hash_secret=hmac_secret,
        bootstrap_platform_admin_email=platform_email,
        bootstrap_platform_admin_password=platform_password,
    )
    state = InMemoryDbState()
    uow = _InMemoryUnitOfWork()
    redis_fake = InMemoryAsyncRedis()

    clinic_repo = _InMemoryClinicRepository(state)
    user_repo = _InMemoryUserRepository(state)
    role_repo = _InMemoryUserRoleRepository(state)
    cred_repo = _InMemoryUserCredentialRepository(state)
    audit_repo = _InMemoryAuditRepository(state)

    password_hasher = PasswordHasher()
    async with uow.transaction() as session:
        clinic = await clinic_repo.create(
            session,
            name="MedHub Demo Clinic",
            default_locale=Locale.ZH_TW.value,
        )
        platform_hash = await password_hasher.hash_password(platform_password)
        await user_repo.create(
            session,
            account_scope=AccountScope.PLATFORM,
            clinic_id=None,
            normalized_email=platform_email,
            display_name="Platform Admin",
            password_hash=platform_hash,
            must_change_password=False,
            is_active=True,
        )

    app = create_app(settings=settings)
    app.state.settings = settings
    app.state.uow = uow
    app.state.redis = cast(Redis, redis_fake)

    app.dependency_overrides[get_clinic_repository] = lambda: clinic_repo
    app.dependency_overrides[get_user_repository] = lambda: user_repo
    app.dependency_overrides[get_user_role_repository] = lambda: role_repo
    app.dependency_overrides[get_user_credential_repository] = lambda: cred_repo
    app.dependency_overrides[get_audit_repository] = lambda: audit_repo

    return AuthIntegrationHarness(
        app=app,
        settings=settings,
        clinic_id=clinic.id,
        platform_email=platform_email,
        platform_password=platform_password,
        is_real_db=False,
        uow=uow,
        redis_client=cast(Redis, redis_fake),
        memory_state=state,
    )
