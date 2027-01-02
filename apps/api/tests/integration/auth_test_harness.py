import asyncio
import copy
import os
from collections.abc import AsyncGenerator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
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
from medhub_api.common.security.permissions import Permission, PermissionOverrideEffect
from medhub_api.main import create_app
from medhub_api.modules.audit.dependencies import get_audit_repository
from medhub_api.modules.audit.enums.audit_event_type import (
    OWNER_ONLY_AUDIT_EVENT_TYPES,
    AuditActorScope,
    AuditEventType,
)
from medhub_api.modules.audit.models.audit_log_model import AuditLogModel
from medhub_api.modules.audit.repositories.audit_repository import AuditRepository
from medhub_api.modules.clinic.dependencies import (
    get_clinic_field_setting_repository,
    get_clinic_repository,
)
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    MANAGED_FIELD_DEFINITIONS,
    FieldSettingScope,
)
from medhub_api.modules.clinic.models.clinic_field_setting_model import ClinicFieldSettingModel
from medhub_api.modules.clinic.models.clinic_model import ClinicModel
from medhub_api.modules.clinic.repositories.clinic_field_setting_repository import (
    ClinicFieldSettingRepository,
    FieldSettingUpsertRow,
)
from medhub_api.modules.clinic.repositories.clinic_repository import ClinicRepository
from medhub_api.modules.patient.dependencies import (
    get_clinic_chart_sequence_repository,
    get_patient_allergy_repository,
    get_patient_clinical_background_repository,
    get_patient_repository,
)
from medhub_api.modules.patient.enums.patient_enums import AllergyItemStatus
from medhub_api.modules.patient.models.patient_allergy_log_model import PatientAllergyLogModel
from medhub_api.modules.patient.models.patient_allergy_model import PatientAllergyModel
from medhub_api.modules.patient.models.patient_clinical_background_model import (
    PatientClinicalBackgroundModel,
)
from medhub_api.modules.patient.models.patient_external_medication_model import (
    PatientExternalMedicationModel,
)
from medhub_api.modules.patient.models.patient_model import PatientModel
from medhub_api.modules.patient.repositories.clinic_chart_sequence_repository import (
    ClinicChartSequenceRepository,
)
from medhub_api.modules.patient.repositories.patient_allergy_repository import (
    PatientAllergyRepository,
)
from medhub_api.modules.patient.repositories.patient_clinical_background_repository import (
    PatientClinicalBackgroundRepository,
)
from medhub_api.modules.patient.repositories.patient_repository import PatientRepository
from medhub_api.modules.registration.dependencies import (
    get_registration_repository,
    get_registration_reschedule_log_repository,
)
from medhub_api.modules.registration.enums.registration_enums import (
    ACTIVE_REGISTRATION_STATUS_VALUES,
    SUSPEND_ELIGIBLE_STATUS_VALUES,
    UNCONSULTED_REGISTRATION_STATUS_VALUES,
    CoverageType,
    RegistrationStatus,
)
from medhub_api.modules.registration.models.registration_model import RegistrationModel
from medhub_api.modules.registration.models.registration_reschedule_log_model import (
    RegistrationRescheduleLogModel,
)
from medhub_api.modules.registration.ports.registration_session_lifecycle_adapter import (
    create_registration_session_lifecycle_port,
)
from medhub_api.modules.registration.repositories.registration_repository import (
    RegistrationRepository,
    SessionRegistrationAggregate,
)
from medhub_api.modules.registration.repositories.registration_reschedule_log_repository import (
    RegistrationRescheduleLogRepository,
)
from medhub_api.modules.registration.use_cases.commands.finalize_suspending_session_if_drained_use_case import (
    FinalizeSuspendingSessionIfDrainedUseCase,
)
from medhub_api.modules.schedule.dependencies import (
    get_clinic_room_repository,
    get_clinic_session_repository,
    get_shift_template_repository,
    get_weekly_schedule_template_repository,
)
from medhub_api.modules.schedule.enums.schedule_enums import (
    DEFAULT_SHIFT_TEMPLATES,
    SessionStatus,
)
from medhub_api.modules.schedule.models.clinic_room_model import ClinicRoomModel
from medhub_api.modules.schedule.models.clinic_session_model import ClinicSessionModel
from medhub_api.modules.schedule.models.shift_template_model import ShiftTemplateModel
from medhub_api.modules.schedule.models.weekly_schedule_template_model import (
    WeeklyScheduleTemplateModel,
)
from medhub_api.modules.schedule.repositories.clinic_room_repository import ClinicRoomRepository
from medhub_api.modules.schedule.repositories.clinic_session_repository import (
    ClinicSessionRepository,
)
from medhub_api.modules.schedule.repositories.shift_template_repository import (
    ShiftTemplateRepository,
)
from medhub_api.modules.schedule.repositories.weekly_schedule_template_repository import (
    WeeklyScheduleTemplateRepository,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)
from medhub_api.modules.schedule.use_cases.commands.finalize_suspending_session_use_case import (
    FinalizeSuspendingSessionUseCase,
)
from medhub_api.modules.staff.dependencies import (
    get_user_credential_repository,
    get_user_permission_override_repository,
    get_user_repository,
    get_user_role_repository,
)
from medhub_api.modules.staff.enums.credential_type import CredentialType
from medhub_api.modules.staff.models.user_credential_model import UserCredentialModel
from medhub_api.modules.staff.models.user_model import UserModel
from medhub_api.modules.staff.models.user_permission_override_model import (
    UserPermissionOverrideModel,
)
from medhub_api.modules.staff.models.user_role_model import UserRoleModel
from medhub_api.modules.staff.repositories.user_credential_repository import (
    UserCredentialRepository,
)
from medhub_api.modules.staff.repositories.user_permission_override_repository import (
    UserPermissionOverrideRepository,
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
    clinic_field_settings: list[ClinicFieldSettingModel] = field(
        default_factory=list[ClinicFieldSettingModel]
    )
    users: list[UserModel] = field(default_factory=list[UserModel])
    user_roles: list[UserRoleModel] = field(default_factory=list[UserRoleModel])
    user_credentials: list[UserCredentialModel] = field(default_factory=list[UserCredentialModel])
    user_permission_overrides: list[UserPermissionOverrideModel] = field(
        default_factory=list[UserPermissionOverrideModel]
    )
    audit_logs: list[AuditLogModel] = field(default_factory=list[AuditLogModel])
    clinic_chart_sequences: dict[UUID, int] = field(default_factory=dict[UUID, int])
    patients: list[PatientModel] = field(default_factory=list[PatientModel])
    patient_clinical_backgrounds: list[PatientClinicalBackgroundModel] = field(
        default_factory=list[PatientClinicalBackgroundModel]
    )
    patient_external_medications: list[PatientExternalMedicationModel] = field(
        default_factory=list[PatientExternalMedicationModel]
    )
    patient_allergies: list[PatientAllergyModel] = field(default_factory=list[PatientAllergyModel])
    patient_allergy_logs: list[PatientAllergyLogModel] = field(
        default_factory=list[PatientAllergyLogModel]
    )
    clinic_rooms: list[ClinicRoomModel] = field(default_factory=list[ClinicRoomModel])
    shift_templates: list[ShiftTemplateModel] = field(default_factory=list[ShiftTemplateModel])
    weekly_schedule_templates: list[WeeklyScheduleTemplateModel] = field(
        default_factory=list[WeeklyScheduleTemplateModel]
    )
    clinic_sessions: list[ClinicSessionModel] = field(default_factory=list[ClinicSessionModel])
    registrations: list[RegistrationModel] = field(default_factory=list[RegistrationModel])
    registration_reschedule_logs: list[RegistrationRescheduleLogModel] = field(
        default_factory=list[RegistrationRescheduleLogModel]
    )
    clinic_row_locks: dict[UUID, asyncio.Lock] = field(default_factory=dict[UUID, asyncio.Lock])
    session_row_locks: dict[UUID, asyncio.Lock] = field(default_factory=dict[UUID, asyncio.Lock])


class _DummySession:
    def __init__(self) -> None:
        self.held_locks: list[asyncio.Lock] = []

    async def flush(self) -> None:
        return None


def _snapshot_state(state: InMemoryDbState) -> tuple[object, ...]:
    return (
        copy.deepcopy(state.clinics),
        copy.deepcopy(state.clinic_field_settings),
        copy.deepcopy(state.users),
        copy.deepcopy(state.user_roles),
        copy.deepcopy(state.user_credentials),
        copy.deepcopy(state.user_permission_overrides),
        copy.deepcopy(state.audit_logs),
        copy.deepcopy(state.clinic_chart_sequences),
        copy.deepcopy(state.patients),
        copy.deepcopy(state.patient_clinical_backgrounds),
        copy.deepcopy(state.patient_external_medications),
        copy.deepcopy(state.patient_allergies),
        copy.deepcopy(state.patient_allergy_logs),
        copy.deepcopy(state.clinic_rooms),
        copy.deepcopy(state.shift_templates),
        copy.deepcopy(state.weekly_schedule_templates),
        copy.deepcopy(state.clinic_sessions),
        copy.deepcopy(state.registrations),
        copy.deepcopy(state.registration_reschedule_logs),
    )


def _restore_state(state: InMemoryDbState, snapshot: tuple[object, ...]) -> None:
    (
        state.clinics,
        state.clinic_field_settings,
        state.users,
        state.user_roles,
        state.user_credentials,
        state.user_permission_overrides,
        state.audit_logs,
        state.clinic_chart_sequences,
        state.patients,
        state.patient_clinical_backgrounds,
        state.patient_external_medications,
        state.patient_allergies,
        state.patient_allergy_logs,
        state.clinic_rooms,
        state.shift_templates,
        state.weekly_schedule_templates,
        state.clinic_sessions,
        state.registrations,
        state.registration_reschedule_logs,
    ) = cast(
        tuple[
            list[ClinicModel],
            list[ClinicFieldSettingModel],
            list[UserModel],
            list[UserRoleModel],
            list[UserCredentialModel],
            list[UserPermissionOverrideModel],
            list[AuditLogModel],
            dict[UUID, int],
            list[PatientModel],
            list[PatientClinicalBackgroundModel],
            list[PatientExternalMedicationModel],
            list[PatientAllergyModel],
            list[PatientAllergyLogModel],
            list[ClinicRoomModel],
            list[ShiftTemplateModel],
            list[WeeklyScheduleTemplateModel],
            list[ClinicSessionModel],
            list[RegistrationModel],
            list[RegistrationRescheduleLogModel],
        ],
        snapshot,
    )


class InMemoryUnitOfWork(UnitOfWork):
    """支援交易 Rollback 與行鎖釋放語意之記憶體 UnitOfWork。"""

    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    @asynccontextmanager
    async def transaction(
        self,
        *,
        clinic_id: UUID | None = None,
        existing_session: AsyncSession | None = None,
    ) -> AsyncGenerator[AsyncSession, None]:
        _ = clinic_id
        if existing_session is not None:
            yield existing_session
            return

        dummy = _DummySession()
        snapshot = _snapshot_state(self._state)
        try:
            yield cast(AsyncSession, dummy)
        except Exception:
            _restore_state(self._state, snapshot)
            raise
        finally:
            for lock in reversed(dummy.held_locks):
                if lock.locked():
                    lock.release()
            dummy.held_locks.clear()

    @asynccontextmanager
    async def read_session(
        self,
        *,
        clinic_id: UUID | None = None,
    ) -> AsyncGenerator[AsyncSession, None]:
        _ = clinic_id
        yield cast(AsyncSession, _DummySession())


class InMemoryClinicRepository(ClinicRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def get_default_clinic(self, session: AsyncSession) -> ClinicModel | None:
        _ = session
        return self._state.clinics[0] if self._state.clinics else None

    async def get_by_id(self, session: AsyncSession, clinic_id: UUID) -> ClinicModel | None:
        _ = session
        return next((c for c in self._state.clinics if c.id == clinic_id), None)

    async def get_by_id_for_update(
        self, session: AsyncSession, clinic_id: UUID
    ) -> ClinicModel | None:
        lock = self._state.clinic_row_locks.setdefault(clinic_id, asyncio.Lock())
        dummy = cast(_DummySession, session)
        if lock not in dummy.held_locks:
            await lock.acquire()
            dummy.held_locks.append(lock)
        return await self.get_by_id(session, clinic_id)

    async def create(
        self,
        session: AsyncSession,
        *,
        name: str,
        default_locale: str,
        address: str = "",
        phone: str = "",
        responsible_doctor_name: str | None = None,
        institution_code: str | None = None,
        specialty: str | None = None,
        practice_license_number: str | None = None,
        allow_password_login: bool = True,
        allow_badge_login: bool = True,
        outpatient_workflow_mode: str = "STRICT_SEPARATED",
        allow_doctor_edit_vital_signs: bool = False,
    ) -> ClinicModel:
        _ = session
        now = datetime.now(UTC)
        clinic = ClinicModel(
            id=uuid4(),
            name=name,
            address=address,
            phone=phone,
            default_locale=default_locale,
            responsible_doctor_name=responsible_doctor_name,
            institution_code=institution_code,
            specialty=specialty,
            practice_license_number=practice_license_number,
            allow_password_login=allow_password_login,
            allow_badge_login=allow_badge_login,
            outpatient_workflow_mode=outpatient_workflow_mode,
            allow_doctor_edit_vital_signs=allow_doctor_edit_vital_signs,
            created_at=now,
            updated_at=now,
        )
        self._state.clinics.append(clinic)
        return clinic

    async def update_profile(
        self,
        session: AsyncSession,
        *,
        clinic: ClinicModel,
        name: str,
        address: str,
        phone: str,
        default_locale: str,
        responsible_doctor_name: str | None,
        institution_code: str | None,
        specialty: str | None,
        practice_license_number: str | None,
    ) -> ClinicModel:
        _ = session
        clinic.name = name
        clinic.address = address
        clinic.phone = phone
        clinic.default_locale = default_locale
        clinic.responsible_doctor_name = responsible_doctor_name
        clinic.institution_code = institution_code
        clinic.specialty = specialty
        clinic.practice_license_number = practice_license_number
        clinic.updated_at = datetime.now(UTC)
        return clinic

    async def update_policies(
        self,
        session: AsyncSession,
        *,
        clinic: ClinicModel,
        allow_password_login: bool,
        allow_badge_login: bool,
        outpatient_workflow_mode: str | None = None,
        allow_doctor_edit_vital_signs: bool | None = None,
    ) -> ClinicModel:
        _ = session
        clinic.allow_password_login = allow_password_login
        clinic.allow_badge_login = allow_badge_login
        if outpatient_workflow_mode is not None:
            clinic.outpatient_workflow_mode = outpatient_workflow_mode
        if allow_doctor_edit_vital_signs is not None:
            clinic.allow_doctor_edit_vital_signs = allow_doctor_edit_vital_signs
        clinic.updated_at = datetime.now(UTC)
        return clinic


class InMemoryClinicFieldSettingRepository(ClinicFieldSettingRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def list_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        scope: FieldSettingScope | None = None,
    ) -> list[ClinicFieldSettingModel]:
        _ = session
        return [
            row
            for row in self._state.clinic_field_settings
            if row.clinic_id == clinic_id and (scope is None or row.scope == scope.value)
        ]

    async def ensure_defaults_for_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[ClinicFieldSettingModel]:
        existing = await self.list_by_clinic(session, clinic_id=clinic_id)
        existing_keys = {(row.scope, row.field_key) for row in existing}
        now = datetime.now(UTC)
        for defn in MANAGED_FIELD_DEFINITIONS:
            key = (defn.scope.value, defn.field_key)
            if key not in existing_keys:
                model = ClinicFieldSettingModel(
                    id=uuid4(),
                    clinic_id=clinic_id,
                    scope=defn.scope.value,
                    field_key=defn.field_key,
                    is_visible=True,
                    is_required=defn.default_is_required,
                    required_roles=[],
                    created_at=now,
                    updated_at=now,
                )
                self._state.clinic_field_settings.append(model)
                existing.append(model)
        return existing

    async def upsert_many(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        rows: Sequence[FieldSettingUpsertRow],
    ) -> list[ClinicFieldSettingModel]:
        existing = await self.list_by_clinic(session, clinic_id=clinic_id)
        existing_map = {(row.scope, row.field_key): row for row in existing}
        now = datetime.now(UTC)
        for item in rows:
            key = (item.scope.value, item.field_key)
            current = existing_map.get(key)
            if current is not None:
                current.is_visible = item.is_visible
                current.is_required = item.is_required
                current.required_roles = list(item.required_roles)
                current.updated_at = now
            else:
                model = ClinicFieldSettingModel(
                    id=uuid4(),
                    clinic_id=clinic_id,
                    scope=item.scope.value,
                    field_key=item.field_key,
                    is_visible=item.is_visible,
                    is_required=item.is_required,
                    required_roles=list(item.required_roles),
                    created_at=now,
                    updated_at=now,
                )
                self._state.clinic_field_settings.append(model)
                existing_map[key] = model
        return list(existing_map.values())


class InMemoryUserRepository(UserRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def get_by_id(self, session: AsyncSession, user_id: UUID) -> UserModel | None:
        _ = session
        return next((u for u in self._state.users if u.id == user_id), None)

    async def get_clinic_user_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_id: UUID,
    ) -> UserModel | None:
        _ = session
        return next(
            (
                u
                for u in self._state.users
                if u.id == user_id
                and u.account_scope == AccountScope.CLINIC.value
                and u.clinic_id == clinic_id
            ),
            None,
        )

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

    async def list_active_clinic_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[UserModel]:
        owners = await self.list_clinic_owners(session, clinic_id=clinic_id)
        return [u for u in owners if u.is_active]

    async def list_active_clinic_users(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[UserModel]:
        _ = session
        return sorted(
            [
                u
                for u in self._state.users
                if u.account_scope == AccountScope.CLINIC.value
                and u.clinic_id == clinic_id
                and u.is_active
            ],
            key=lambda u: (u.created_at, str(u.id)),
        )

    async def list_clinic_users_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_ids: list[UUID],
    ) -> list[UserModel]:
        _ = session
        target_ids = set(user_ids)
        return [
            u
            for u in self._state.users
            if u.account_scope == AccountScope.CLINIC.value
            and u.clinic_id == clinic_id
            and u.id in target_ids
        ]

    async def count_active_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> int:
        return len(await self.list_active_clinic_owners(session, clinic_id=clinic_id))

    async def count_active_badged_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> int:
        active_owners = await self.list_active_clinic_owners(session, clinic_id=clinic_id)
        badged_ids = {
            c.user_id
            for c in self._state.user_credentials
            if c.credential_type == CredentialType.STAFF_BADGE.value
        }
        return sum(1 for owner in active_owners if owner.id in badged_ids)

    async def list_clinic_staff_paginated(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        keyword: str | None = None,
        role: ClinicRole | None = None,
        is_active: bool | None = None,
        has_bound_badge: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[UserModel], int]:
        _ = session
        filtered = [
            u
            for u in self._state.users
            if u.account_scope == AccountScope.CLINIC.value and u.clinic_id == clinic_id
        ]
        if keyword is not None and keyword.strip():
            needle = keyword.strip().lower()
            filtered = [
                u
                for u in filtered
                if needle in u.display_name.lower()
                or needle in u.email.lower()
                or (u.employee_code is not None and needle in u.employee_code.lower())
            ]
        if role is not None:
            role_user_ids = {r.user_id for r in self._state.user_roles if r.role == role.value}
            filtered = [u for u in filtered if u.id in role_user_ids]
        if is_active is not None:
            filtered = [u for u in filtered if u.is_active is is_active]
        if has_bound_badge is not None:
            badged_ids = {
                c.user_id
                for c in self._state.user_credentials
                if c.credential_type == CredentialType.STAFF_BADGE.value
            }
            filtered = [
                u
                for u in filtered
                if (u.id in badged_ids if has_bound_badge else u.id not in badged_ids)
            ]

        filtered.sort(key=lambda u: (u.created_at, str(u.id)))
        total = len(filtered)
        start = (page - 1) * page_size
        return filtered[start : start + page_size], total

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
        medical_license_number: str | None = None,
        controlled_drug_license_number: str | None = None,
        job_title: str | None = None,
        employee_code: str | None = None,
        phone: str | None = None,
        notes: str | None = None,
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
            medical_license_number=medical_license_number,
            controlled_drug_license_number=controlled_drug_license_number,
            job_title=job_title,
            employee_code=employee_code,
            phone=phone,
            notes=notes,
            is_active=is_active,
            created_at=now,
            updated_at=now,
        )
        self._state.users.append(user)
        return user

    async def update_staff_profile(
        self,
        session: AsyncSession,
        *,
        user: UserModel,
        normalized_email: str,
        display_name: str,
        medical_license_number: str | None,
        controlled_drug_license_number: str | None,
        job_title: str | None,
        employee_code: str | None,
        phone: str | None,
        notes: str | None,
    ) -> UserModel:
        _ = session
        user.email = normalized_email
        user.display_name = display_name
        user.medical_license_number = medical_license_number
        user.controlled_drug_license_number = controlled_drug_license_number
        user.job_title = job_title
        user.employee_code = employee_code
        user.phone = phone
        user.notes = notes
        user.updated_at = datetime.now(UTC)
        return user

    async def set_active(
        self,
        session: AsyncSession,
        *,
        user: UserModel,
        is_active: bool,
    ) -> UserModel:
        _ = session
        user.is_active = is_active
        user.updated_at = datetime.now(UTC)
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


class InMemoryUserRoleRepository(UserRoleRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def list_roles_by_user_id(
        self,
        session: AsyncSession,
        user_id: UUID,
    ) -> list[ClinicRole]:
        _ = session
        return [ClinicRole(r.role) for r in self._state.user_roles if r.user_id == user_id]

    async def list_roles_by_user_ids(
        self,
        session: AsyncSession,
        user_ids: Sequence[UUID],
    ) -> dict[UUID, list[ClinicRole]]:
        _ = session
        id_set = set(user_ids)
        mapping: dict[UUID, list[ClinicRole]] = {}
        for row in self._state.user_roles:
            if row.user_id in id_set:
                mapping.setdefault(row.user_id, []).append(ClinicRole(row.role))
        return mapping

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

    async def replace_roles(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        roles: Sequence[ClinicRole],
    ) -> list[UserRoleModel]:
        self._state.user_roles = [r for r in self._state.user_roles if r.user_id != user_id]
        return await self.add_roles(session, user_id=user_id, roles=roles)


class InMemoryUserCredentialRepository(UserCredentialRepository):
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

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_id: UUID,
        credential_type: CredentialType,
        credential_hash: str,
        display_hint: str,
    ) -> UserCredentialModel:
        _ = session
        model = UserCredentialModel(
            id=uuid4(),
            clinic_id=clinic_id,
            user_id=user_id,
            credential_type=credential_type.value,
            credential_hash=credential_hash,
            display_hint=display_hint,
            created_at=datetime.now(UTC),
        )
        self._state.user_credentials.append(model)
        return model

    async def delete_for_user(
        self,
        session: AsyncSession,
        *,
        user_id: UUID,
        credential_type: CredentialType | None = None,
    ) -> list[str]:
        _ = session
        removed: list[str] = []
        kept: list[UserCredentialModel] = []
        for cred in self._state.user_credentials:
            matches = cred.user_id == user_id and (
                credential_type is None or cred.credential_type == credential_type.value
            )
            if matches:
                removed.append(cred.display_hint)
            else:
                kept.append(cred)
        self._state.user_credentials = kept
        return removed


class InMemoryUserPermissionOverrideRepository(UserPermissionOverrideRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def list_by_user_id(
        self,
        session: AsyncSession,
        user_id: UUID,
    ) -> list[tuple[Permission, PermissionOverrideEffect]]:
        _ = session
        rows = [o for o in self._state.user_permission_overrides if o.user_id == user_id]
        rows.sort(key=lambda item: item.permission)
        return [(Permission(r.permission), PermissionOverrideEffect(r.effect)) for r in rows]

    async def list_by_user_ids(
        self,
        session: AsyncSession,
        user_ids: Sequence[UUID],
    ) -> dict[UUID, list[tuple[Permission, PermissionOverrideEffect]]]:
        _ = session
        id_set = set(user_ids)
        mapping: dict[UUID, list[tuple[Permission, PermissionOverrideEffect]]] = {}
        for row in self._state.user_permission_overrides:
            if row.user_id in id_set:
                mapping.setdefault(row.user_id, []).append(
                    (Permission(row.permission), PermissionOverrideEffect(row.effect))
                )
        return mapping

    async def replace_for_user(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_id: UUID,
        overrides: Sequence[tuple[Permission, PermissionOverrideEffect]],
    ) -> list[UserPermissionOverrideModel]:
        _ = session
        self._state.user_permission_overrides = [
            o for o in self._state.user_permission_overrides if o.user_id != user_id
        ]
        now = datetime.now(UTC)
        created: list[UserPermissionOverrideModel] = []
        for permission, effect in overrides:
            rec = UserPermissionOverrideModel(
                id=uuid4(),
                clinic_id=clinic_id,
                user_id=user_id,
                permission=permission.value,
                effect=effect.value,
                created_at=now,
                updated_at=now,
            )
            self._state.user_permission_overrides.append(rec)
            created.append(rec)
        return created


class InMemoryAuditRepository(AuditRepository):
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


class InMemoryClinicChartSequenceRepository(ClinicChartSequenceRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def ensure_for_clinic(self, session: AsyncSession, *, clinic_id: UUID) -> None:
        _ = session
        self._state.clinic_chart_sequences.setdefault(clinic_id, 1)

    async def allocate_next_number(self, session: AsyncSession, *, clinic_id: UUID) -> int:
        _ = session
        current = self._state.clinic_chart_sequences.get(clinic_id, 1)
        self._state.clinic_chart_sequences[clinic_id] = current + 1
        return current


class InMemoryPatientRepository(PatientRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> PatientModel | None:
        _ = session
        return next(
            (p for p in self._state.patients if p.clinic_id == clinic_id and p.id == patient_id),
            None,
        )

    async def find_by_document(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        id_type: str,
        id_number: str,
        exclude_patient_id: UUID | None = None,
    ) -> PatientModel | None:
        _ = session
        return next(
            (
                p
                for p in self._state.patients
                if p.clinic_id == clinic_id
                and p.id_type == id_type
                and p.id_number == id_number
                and (exclude_patient_id is None or p.id != exclude_patient_id)
            ),
            None,
        )

    async def find_potential_duplicates(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        name: str,
        birth_date: date,
        phone: str | None,
    ) -> list[PatientModel]:
        _ = session
        lower_name = name.lower()
        matches = [
            p
            for p in self._state.patients
            if p.clinic_id == clinic_id
            and p.name.lower() == lower_name
            and (p.birth_date == birth_date or (phone is not None and p.phone == phone))
        ]
        matches.sort(key=lambda item: item.created_at)
        return matches[:10]

    async def list_paginated(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[PatientModel], int]:
        _ = session
        filtered = [p for p in self._state.patients if p.clinic_id == clinic_id]
        if keyword is not None and keyword.strip():
            needle = keyword.strip().lower()
            filtered = [
                p
                for p in filtered
                if needle in p.name.lower()
                or (p.phone is not None and needle in p.phone.lower())
                or (p.id_number is not None and needle in p.id_number.lower())
                or needle in p.birth_date.isoformat().lower()
                or needle in p.chart_no.lower()
            ]
        filtered.sort(key=lambda item: (item.created_at, item.chart_no), reverse=True)
        total = len(filtered)
        start = (page - 1) * page_size
        return filtered[start : start + page_size], total

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        chart_no: str,
        name: str,
        gender: str,
        birth_date: date,
        phone: str | None,
        address: str | None,
        id_type: str,
        id_number: str | None,
        emergency_contact_name: str | None,
        emergency_contact_relation: str | None,
        emergency_contact_phone: str | None,
        notes: str | None,
        allergy_status: str = "NOT_ASSESSED",
        major_clinical_notes: str | None = None,
        allergy_updated_by_id: UUID | None = None,
        allergy_updated_by_name: str | None = None,
        allergy_updated_at: datetime | None = None,
    ) -> PatientModel:
        _ = session
        now = datetime.now(UTC)
        patient = PatientModel(
            id=uuid4(),
            clinic_id=clinic_id,
            chart_no=chart_no,
            name=name,
            gender=gender,
            birth_date=birth_date,
            phone=phone,
            address=address,
            id_type=id_type,
            id_number=id_number,
            emergency_contact_name=emergency_contact_name,
            emergency_contact_relation=emergency_contact_relation,
            emergency_contact_phone=emergency_contact_phone,
            notes=notes,
            allergy_status=allergy_status,
            major_clinical_notes=major_clinical_notes,
            allergy_updated_by_id=allergy_updated_by_id,
            allergy_updated_by_name=allergy_updated_by_name,
            allergy_updated_at=allergy_updated_at,
            created_at=now,
            updated_at=now,
        )
        self._state.patients.append(patient)
        return patient

    async def update_admin_profile(
        self,
        session: AsyncSession,
        *,
        patient: PatientModel,
        name: str,
        gender: str,
        birth_date: date,
        phone: str | None,
        address: str | None,
        id_type: str,
        id_number: str | None,
        emergency_contact_name: str | None,
        emergency_contact_relation: str | None,
        emergency_contact_phone: str | None,
        notes: str | None,
    ) -> PatientModel:
        _ = session
        patient.name = name
        patient.gender = gender
        patient.birth_date = birth_date
        patient.phone = phone
        patient.address = address
        patient.id_type = id_type
        patient.id_number = id_number
        patient.emergency_contact_name = emergency_contact_name
        patient.emergency_contact_relation = emergency_contact_relation
        patient.emergency_contact_phone = emergency_contact_phone
        patient.notes = notes
        patient.updated_at = datetime.now(UTC)
        return patient

    async def update_allergy_header(
        self,
        session: AsyncSession,
        *,
        patient: PatientModel,
        allergy_status: str,
        major_clinical_notes: str | None,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientModel:
        _ = session
        now = datetime.now(UTC)
        patient.allergy_status = allergy_status
        patient.major_clinical_notes = major_clinical_notes
        patient.allergy_updated_by_id = updated_by_id
        patient.allergy_updated_by_name = updated_by_name
        patient.allergy_updated_at = now
        patient.updated_at = now
        return patient

    async def list_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_ids: Sequence[UUID],
    ) -> dict[UUID, PatientModel]:
        _ = session
        id_set = set(patient_ids)
        return {
            p.id: p for p in self._state.patients if p.clinic_id == clinic_id and p.id in id_set
        }

    async def find_ids_matching_keyword(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        keyword: str,
    ) -> list[UUID]:
        _ = session
        cleaned = keyword.strip().lower()
        if not cleaned:
            return []
        return [
            p.id
            for p in self._state.patients
            if p.clinic_id == clinic_id
            and (
                cleaned in p.name.lower()
                or cleaned in p.chart_no.lower()
                or (p.phone is not None and cleaned in p.phone.lower())
            )
        ]


class InMemoryPatientClinicalBackgroundRepository(PatientClinicalBackgroundRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def get_background_by_patient_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> PatientClinicalBackgroundModel | None:
        _ = session
        return next(
            (
                bg
                for bg in self._state.patient_clinical_backgrounds
                if bg.clinic_id == clinic_id and bg.patient_id == patient_id
            ),
            None,
        )

    async def upsert_background(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        past_medical_history: str | None,
        surgical_history: str | None,
        family_social_history: str | None,
        special_notes: str | None,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientClinicalBackgroundModel:
        existing = await self.get_background_by_patient_id(
            session, clinic_id=clinic_id, patient_id=patient_id
        )
        now = datetime.now(UTC)
        if existing is not None:
            existing.past_medical_history = past_medical_history
            existing.surgical_history = surgical_history
            existing.family_social_history = family_social_history
            existing.special_notes = special_notes
            existing.updated_by_id = updated_by_id
            existing.updated_by_name = updated_by_name
            existing.updated_at = now
            return existing
        model = PatientClinicalBackgroundModel(
            patient_id=patient_id,
            clinic_id=clinic_id,
            past_medical_history=past_medical_history,
            surgical_history=surgical_history,
            family_social_history=family_social_history,
            special_notes=special_notes,
            updated_by_id=updated_by_id,
            updated_by_name=updated_by_name,
            created_at=now,
            updated_at=now,
        )
        self._state.patient_clinical_backgrounds.append(model)
        return model

    async def list_external_medications(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> list[PatientExternalMedicationModel]:
        _ = session
        items = [
            m
            for m in self._state.patient_external_medications
            if m.clinic_id == clinic_id and m.patient_id == patient_id
        ]
        items.sort(key=lambda item: (not item.is_active, item.created_at))
        return items

    async def create_external_medication(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        source_institution_name: str | None,
        medication_text: str,
        dosage_note: str | None,
        source_type: str,
        is_active: bool,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientExternalMedicationModel:
        _ = session
        now = datetime.now(UTC)
        model = PatientExternalMedicationModel(
            id=uuid4(),
            clinic_id=clinic_id,
            patient_id=patient_id,
            source_institution_name=source_institution_name,
            medication_text=medication_text,
            dosage_note=dosage_note,
            source_type=source_type,
            source_clinic_id=None,
            is_active=is_active,
            updated_by_id=updated_by_id,
            updated_by_name=updated_by_name,
            created_at=now,
            updated_at=now,
        )
        self._state.patient_external_medications.append(model)
        return model

    async def update_external_medication(
        self,
        session: AsyncSession,
        *,
        medication: PatientExternalMedicationModel,
        source_institution_name: str | None,
        medication_text: str,
        dosage_note: str | None,
        is_active: bool,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientExternalMedicationModel:
        _ = session
        medication.source_institution_name = source_institution_name
        medication.medication_text = medication_text
        medication.dosage_note = dosage_note
        medication.is_active = is_active
        medication.updated_by_id = updated_by_id
        medication.updated_by_name = updated_by_name
        medication.updated_at = datetime.now(UTC)
        return medication

    async def deactivate_external_medication(
        self,
        session: AsyncSession,
        *,
        medication: PatientExternalMedicationModel,
        updated_by_id: UUID,
        updated_by_name: str,
    ) -> PatientExternalMedicationModel:
        _ = session
        medication.is_active = False
        medication.updated_by_id = updated_by_id
        medication.updated_by_name = updated_by_name
        medication.updated_at = datetime.now(UTC)
        return medication


class InMemoryPatientAllergyRepository(PatientAllergyRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def list_items_by_patient(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> list[PatientAllergyModel]:
        _ = session
        items = [
            it
            for it in self._state.patient_allergies
            if it.clinic_id == clinic_id and it.patient_id == patient_id
        ]
        items.sort(key=lambda item: item.created_at)
        return items

    async def create_item(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        substance: str,
        category: str,
        reaction: str | None,
        severity: str,
        note: str | None,
        created_by_id: UUID,
        created_by_name: str,
    ) -> PatientAllergyModel:
        _ = session
        now = datetime.now(UTC)
        model = PatientAllergyModel(
            id=uuid4(),
            clinic_id=clinic_id,
            patient_id=patient_id,
            substance=substance,
            category=category,
            reaction=reaction,
            severity=severity,
            note=note,
            status=AllergyItemStatus.ACTIVE.value,
            created_by_id=created_by_id,
            created_by_name=created_by_name,
            removed_by_id=None,
            removed_by_name=None,
            removed_at=None,
            removal_reason=None,
            created_at=now,
            updated_at=now,
        )
        self._state.patient_allergies.append(model)
        return model

    async def update_active_item(
        self,
        session: AsyncSession,
        *,
        item: PatientAllergyModel,
        substance: str,
        category: str,
        reaction: str | None,
        severity: str,
        note: str | None,
    ) -> PatientAllergyModel:
        _ = session
        item.substance = substance
        item.category = category
        item.reaction = reaction
        item.severity = severity
        item.note = note
        item.updated_at = datetime.now(UTC)
        return item

    async def mark_item_removed(
        self,
        session: AsyncSession,
        *,
        item: PatientAllergyModel,
        removed_by_id: UUID,
        removed_by_name: str,
        removal_reason: str | None,
    ) -> PatientAllergyModel:
        _ = session
        now = datetime.now(UTC)
        item.status = AllergyItemStatus.REMOVED.value
        item.removed_by_id = removed_by_id
        item.removed_by_name = removed_by_name
        item.removed_at = now
        item.removal_reason = removal_reason
        item.updated_at = now
        return item

    async def list_logs_by_patient(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
    ) -> list[PatientAllergyLogModel]:
        _ = session
        logs = [
            log
            for log in self._state.patient_allergy_logs
            if log.clinic_id == clinic_id and log.patient_id == patient_id
        ]
        logs.sort(key=lambda item: item.created_at, reverse=True)
        return logs

    async def create_log(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_id: UUID,
        actor_user_id: UUID,
        actor_display_name: str,
        action_type: str,
        before_snapshot: dict[str, object],
        after_snapshot: dict[str, object],
    ) -> PatientAllergyLogModel:
        _ = session
        log = PatientAllergyLogModel(
            id=uuid4(),
            clinic_id=clinic_id,
            patient_id=patient_id,
            actor_user_id=actor_user_id,
            actor_display_name=actor_display_name,
            action_type=action_type,
            before_snapshot=before_snapshot,
            after_snapshot=after_snapshot,
            created_at=datetime.now(UTC),
        )
        self._state.patient_allergy_logs.append(log)
        return log


class InMemoryClinicRoomRepository(ClinicRoomRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def list_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        include_inactive: bool = True,
    ) -> list[ClinicRoomModel]:
        _ = session
        items = [
            room
            for room in self._state.clinic_rooms
            if room.clinic_id == clinic_id and (include_inactive or room.is_active)
        ]
        return sorted(items, key=lambda r: (r.sort_order, r.created_at, str(r.id)))

    async def list_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_ids: list[UUID],
    ) -> dict[UUID, ClinicRoomModel]:
        _ = session
        target = set(room_ids)
        return {
            r.id: r for r in self._state.clinic_rooms if r.clinic_id == clinic_id and r.id in target
        }

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_id: UUID,
    ) -> ClinicRoomModel | None:
        _ = session
        return next(
            (r for r in self._state.clinic_rooms if r.clinic_id == clinic_id and r.id == room_id),
            None,
        )

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_id: UUID,
    ) -> ClinicRoomModel | None:
        return await self.get_by_id(session, clinic_id=clinic_id, room_id=room_id)

    async def find_active_by_normalized_name(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized_name: str,
        exclude_room_id: UUID | None = None,
    ) -> ClinicRoomModel | None:
        _ = session
        return next(
            (
                r
                for r in self._state.clinic_rooms
                if r.clinic_id == clinic_id
                and r.is_active
                and r.name.strip().lower() == normalized_name
                and (exclude_room_id is None or r.id != exclude_room_id)
            ),
            None,
        )

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        name: str,
        room_code: str | None,
        description: str | None,
        sort_order: int,
    ) -> ClinicRoomModel:
        _ = session
        now = datetime.now(UTC)
        room = ClinicRoomModel(
            id=uuid4(),
            clinic_id=clinic_id,
            name=name,
            room_code=room_code,
            description=description,
            sort_order=sort_order,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self._state.clinic_rooms.append(room)
        return room

    async def update(
        self,
        session: AsyncSession,
        *,
        room: ClinicRoomModel,
        name: str,
        room_code: str | None,
        description: str | None,
        sort_order: int,
        is_active: bool,
    ) -> ClinicRoomModel:
        _ = session
        room.name = name
        room.room_code = room_code
        room.description = description
        room.sort_order = sort_order
        room.is_active = is_active
        room.updated_at = datetime.now(UTC)
        return room


class InMemoryShiftTemplateRepository(ShiftTemplateRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def count_all_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> int:
        _ = session
        return sum(1 for item in self._state.shift_templates if item.clinic_id == clinic_id)

    async def list_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        include_inactive: bool = True,
    ) -> list[ShiftTemplateModel]:
        _ = session
        items = [
            item
            for item in self._state.shift_templates
            if item.clinic_id == clinic_id and (include_inactive or item.is_active)
        ]
        return sorted(
            items,
            key=lambda s: (s.start_time, s.sort_order, s.created_at, str(s.id)),
        )

    async def list_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        shift_template_ids: list[UUID],
    ) -> dict[UUID, ShiftTemplateModel]:
        _ = session
        target = set(shift_template_ids)
        return {
            s.id: s
            for s in self._state.shift_templates
            if s.clinic_id == clinic_id and s.id in target
        }

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        shift_template_id: UUID,
    ) -> ShiftTemplateModel | None:
        _ = session
        return next(
            (
                s
                for s in self._state.shift_templates
                if s.clinic_id == clinic_id and s.id == shift_template_id
            ),
            None,
        )

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        shift_template_id: UUID,
    ) -> ShiftTemplateModel | None:
        return await self.get_by_id(
            session, clinic_id=clinic_id, shift_template_id=shift_template_id
        )

    async def find_active_by_normalized_name(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized_name: str,
        exclude_shift_id: UUID | None = None,
    ) -> ShiftTemplateModel | None:
        _ = session
        return next(
            (
                s
                for s in self._state.shift_templates
                if s.clinic_id == clinic_id
                and s.is_active
                and s.name.strip().lower() == normalized_name
                and (exclude_shift_id is None or s.id != exclude_shift_id)
            ),
            None,
        )

    async def ensure_defaults_for_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[ShiftTemplateModel]:
        total = await self.count_all_by_clinic(session, clinic_id=clinic_id)
        if total > 0:
            return []
        now = datetime.now(UTC)
        created: list[ShiftTemplateModel] = []
        for spec in DEFAULT_SHIFT_TEMPLATES:
            model = ShiftTemplateModel(
                id=uuid4(),
                clinic_id=clinic_id,
                code=spec.code,
                name=spec.name,
                start_time=spec.start_time,
                end_time=spec.end_time,
                overlap_priority=spec.overlap_priority,
                sort_order=spec.sort_order,
                is_active=True,
                created_at=now,
                updated_at=now,
            )
            self._state.shift_templates.append(model)
            created.append(model)
        return created

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        name: str,
        start_time: time,
        end_time: time,
        overlap_priority: int,
        sort_order: int,
        code: str | None = None,
    ) -> ShiftTemplateModel:
        _ = session
        now = datetime.now(UTC)
        model = ShiftTemplateModel(
            id=uuid4(),
            clinic_id=clinic_id,
            code=code,
            name=name,
            start_time=start_time,
            end_time=end_time,
            overlap_priority=overlap_priority,
            sort_order=sort_order,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self._state.shift_templates.append(model)
        return model

    async def update(
        self,
        session: AsyncSession,
        *,
        shift: ShiftTemplateModel,
        name: str,
        start_time: time,
        end_time: time,
        overlap_priority: int,
        sort_order: int,
        is_active: bool,
    ) -> ShiftTemplateModel:
        _ = session
        shift.name = name
        shift.start_time = start_time
        shift.end_time = end_time
        shift.overlap_priority = overlap_priority
        shift.sort_order = sort_order
        shift.is_active = is_active
        shift.updated_at = datetime.now(UTC)
        return shift

    async def update_overlap_priorities(
        self,
        session: AsyncSession,
        *,
        updates: list[tuple[ShiftTemplateModel, int]],
    ) -> None:
        _ = session
        now = datetime.now(UTC)
        for shift, new_priority in updates:
            shift.overlap_priority = new_priority
            shift.updated_at = now


class InMemoryWeeklyScheduleTemplateRepository(WeeklyScheduleTemplateRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def list_by_clinic(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        only_active: bool = False,
    ) -> list[WeeklyScheduleTemplateModel]:
        _ = session
        items = [
            tpl
            for tpl in self._state.weekly_schedule_templates
            if tpl.clinic_id == clinic_id and (not only_active or tpl.is_active)
        ]
        return sorted(items, key=lambda t: (t.day_of_week, t.created_at, str(t.id)))

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        template_id: UUID,
    ) -> WeeklyScheduleTemplateModel | None:
        _ = session
        return next(
            (
                tpl
                for tpl in self._state.weekly_schedule_templates
                if tpl.clinic_id == clinic_id and tpl.id == template_id
            ),
            None,
        )

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        template_id: UUID,
    ) -> WeeklyScheduleTemplateModel | None:
        return await self.get_by_id(session, clinic_id=clinic_id, template_id=template_id)

    async def find_active_duplicate(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        day_of_week: int,
        shift_template_id: UUID,
        room_id: UUID,
        exclude_template_id: UUID | None = None,
    ) -> WeeklyScheduleTemplateModel | None:
        _ = session
        return next(
            (
                tpl
                for tpl in self._state.weekly_schedule_templates
                if tpl.clinic_id == clinic_id
                and tpl.is_active
                and tpl.day_of_week == day_of_week
                and tpl.shift_template_id == shift_template_id
                and tpl.room_id == room_id
                and (exclude_template_id is None or tpl.id != exclude_template_id)
            ),
            None,
        )

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        day_of_week: int,
        shift_template_id: UUID,
        room_id: UUID,
        practitioner_id: UUID,
        default_max_quota: int | None,
        notes: str | None,
    ) -> WeeklyScheduleTemplateModel:
        _ = session
        now = datetime.now(UTC)
        model = WeeklyScheduleTemplateModel(
            id=uuid4(),
            clinic_id=clinic_id,
            day_of_week=day_of_week,
            shift_template_id=shift_template_id,
            room_id=room_id,
            practitioner_id=practitioner_id,
            default_max_quota=default_max_quota,
            notes=notes,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self._state.weekly_schedule_templates.append(model)
        return model

    async def update(
        self,
        session: AsyncSession,
        *,
        template: WeeklyScheduleTemplateModel,
        day_of_week: int,
        shift_template_id: UUID,
        room_id: UUID,
        practitioner_id: UUID,
        default_max_quota: int | None,
        notes: str | None,
        is_active: bool,
    ) -> WeeklyScheduleTemplateModel:
        _ = session
        template.day_of_week = day_of_week
        template.shift_template_id = shift_template_id
        template.room_id = room_id
        template.practitioner_id = practitioner_id
        template.default_max_quota = default_max_quota
        template.notes = notes
        template.is_active = is_active
        template.updated_at = datetime.now(UTC)
        return template

    async def delete(
        self,
        session: AsyncSession,
        *,
        template: WeeklyScheduleTemplateModel,
    ) -> None:
        _ = session
        # 模擬 PostgreSQL ON DELETE SET NULL
        for cs in self._state.clinic_sessions:
            if cs.source_weekly_template_id == template.id:
                cs.source_weekly_template_id = None
        self._state.weekly_schedule_templates = [
            item for item in self._state.weekly_schedule_templates if item.id != template.id
        ]


class InMemoryClinicSessionRepository(ClinicSessionRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def list_by_clinic_and_range(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        start_date: date,
        end_date: date,
        room_id: UUID | None = None,
        practitioner_id: UUID | None = None,
        status: SessionStatus | None = None,
        exclude_suspended: bool = False,
    ) -> list[ClinicSessionModel]:
        _ = session
        items = [
            cs
            for cs in self._state.clinic_sessions
            if cs.clinic_id == clinic_id
            and start_date <= cs.session_date <= end_date
            and (room_id is None or cs.room_id == room_id)
            and (practitioner_id is None or cs.practitioner_id == practitioner_id)
            and (status is None or cs.status == status.value)
            and (not exclude_suspended or cs.status != SessionStatus.SUSPENDED.value)
        ]
        return sorted(
            items,
            key=lambda s: (s.session_date, s.start_time, s.room_name_snapshot, s.created_at),
        )

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> ClinicSessionModel | None:
        _ = session
        return next(
            (
                cs
                for cs in self._state.clinic_sessions
                if cs.clinic_id == clinic_id and cs.id == session_id
            ),
            None,
        )

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> ClinicSessionModel | None:
        return await self.get_by_id(session, clinic_id=clinic_id, session_id=session_id)

    async def find_overlapping_in_room(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_id: UUID,
        starts_at: datetime,
        ends_at: datetime,
        exclude_session_id: UUID | None = None,
    ) -> list[ClinicSessionModel]:
        _ = session
        return sorted(
            [
                cs
                for cs in self._state.clinic_sessions
                if cs.clinic_id == clinic_id
                and cs.room_id == room_id
                and cs.status != SessionStatus.SUSPENDED.value
                and cs.starts_at < ends_at
                and cs.ends_at > starts_at
                and (exclude_session_id is None or cs.id != exclude_session_id)
            ],
            key=lambda s: s.starts_at,
        )

    async def find_overlapping_for_practitioner(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        practitioner_id: UUID,
        starts_at: datetime,
        ends_at: datetime,
        exclude_session_id: UUID | None = None,
    ) -> list[ClinicSessionModel]:
        _ = session
        return sorted(
            [
                cs
                for cs in self._state.clinic_sessions
                if cs.clinic_id == clinic_id
                and cs.practitioner_id == practitioner_id
                and cs.status != SessionStatus.SUSPENDED.value
                and cs.starts_at < ends_at
                and cs.ends_at > starts_at
                and (exclude_session_id is None or cs.id != exclude_session_id)
            ],
            key=lambda s: s.starts_at,
        )

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_date: date,
        room_id: UUID,
        room_name_snapshot: str,
        shift_template_id: UUID | None,
        shift_name_snapshot: str,
        start_time: time,
        end_time: time,
        starts_at: datetime,
        ends_at: datetime,
        practitioner_id: UUID,
        practitioner_name_snapshot: str,
        practitioner_role_snapshot: str,
        max_quota: int | None,
        source_weekly_template_id: UUID | None,
        notes: str | None,
    ) -> ClinicSessionModel:
        _ = session
        now = datetime.now(UTC)
        model = ClinicSessionModel(
            id=uuid4(),
            clinic_id=clinic_id,
            session_date=session_date,
            room_id=room_id,
            room_name_snapshot=room_name_snapshot,
            shift_template_id=shift_template_id,
            shift_name_snapshot=shift_name_snapshot,
            start_time=start_time,
            end_time=end_time,
            starts_at=starts_at,
            ends_at=ends_at,
            practitioner_id=practitioner_id,
            practitioner_name_snapshot=practitioner_name_snapshot,
            practitioner_role_snapshot=practitioner_role_snapshot,
            max_quota=max_quota,
            next_sequence_no=0,
            status=SessionStatus.OPEN.value,
            source_weekly_template_id=source_weekly_template_id,
            notes=notes,
            suspended_at=None,
            suspend_reason=None,
            closed_at=None,
            created_at=now,
            updated_at=now,
        )
        self._state.clinic_sessions.append(model)
        return model

    async def update_quota_and_notes(
        self,
        session: AsyncSession,
        *,
        clinic_session: ClinicSessionModel,
        max_quota: int | None,
        notes: str | None,
    ) -> ClinicSessionModel:
        _ = session
        clinic_session.max_quota = max_quota
        clinic_session.notes = notes
        clinic_session.updated_at = datetime.now(UTC)
        return clinic_session

    async def substitute_practitioner(
        self,
        session: AsyncSession,
        *,
        clinic_session: ClinicSessionModel,
        practitioner_id: UUID,
        practitioner_name_snapshot: str,
        practitioner_role_snapshot: str,
    ) -> ClinicSessionModel:
        _ = session
        clinic_session.practitioner_id = practitioner_id
        clinic_session.practitioner_name_snapshot = practitioner_name_snapshot
        clinic_session.practitioner_role_snapshot = practitioner_role_snapshot
        clinic_session.updated_at = datetime.now(UTC)
        return clinic_session

    async def list_ids_by_clinic_and_date_range(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        start_date: date | None,
        end_date: date | None,
    ) -> list[UUID]:
        _ = session
        return [
            cs.id
            for cs in self._state.clinic_sessions
            if cs.clinic_id == clinic_id
            and (start_date is None or cs.session_date >= start_date)
            and (end_date is None or cs.session_date <= end_date)
        ]

    async def list_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_ids: Sequence[UUID],
    ) -> dict[UUID, ClinicSessionModel]:
        _ = session
        id_set = set(session_ids)
        return {
            cs.id: cs
            for cs in self._state.clinic_sessions
            if cs.clinic_id == clinic_id and cs.id in id_set
        }

    async def list_by_ids_for_update_ordered(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_ids: Sequence[UUID],
    ) -> list[ClinicSessionModel]:
        ordered_unique_ids = sorted(set(session_ids))
        dummy = cast(_DummySession, session)
        for sid in ordered_unique_ids:
            lock = self._state.session_row_locks.setdefault(sid, asyncio.Lock())
            if lock not in dummy.held_locks:
                await lock.acquire()
                dummy.held_locks.append(lock)
        by_id = {
            cs.id: cs
            for cs in self._state.clinic_sessions
            if cs.clinic_id == clinic_id and cs.id in set(ordered_unique_ids)
        }
        return [by_id[sid] for sid in ordered_unique_ids if sid in by_id]

    async def suspend(
        self,
        session: AsyncSession,
        *,
        clinic_session: ClinicSessionModel,
        reason: str | None,
        target_status: SessionStatus = SessionStatus.SUSPENDED,
    ) -> ClinicSessionModel:
        _ = session
        now = datetime.now(UTC)
        clinic_session.status = target_status.value
        clinic_session.suspended_at = now
        clinic_session.suspend_reason = reason
        clinic_session.updated_at = now
        return clinic_session

    async def finalize_suspending(
        self,
        session: AsyncSession,
        *,
        clinic_session: ClinicSessionModel,
    ) -> ClinicSessionModel:
        _ = session
        now = datetime.now(UTC)
        clinic_session.status = SessionStatus.SUSPENDED.value
        if clinic_session.suspended_at is None:
            clinic_session.suspended_at = now
        clinic_session.updated_at = now
        return clinic_session

    async def increment_sequence_no(
        self,
        session: AsyncSession,
        *,
        clinic_session: ClinicSessionModel,
    ) -> int:
        _ = session
        clinic_session.next_sequence_no += 1
        clinic_session.updated_at = datetime.now(UTC)
        return clinic_session.next_sequence_no


class InMemoryRegistrationRepository(RegistrationRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def get_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
    ) -> RegistrationModel | None:
        _ = session
        return next(
            (
                r
                for r in self._state.registrations
                if r.clinic_id == clinic_id and r.id == registration_id
            ),
            None,
        )

    async def get_by_id_for_update(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
    ) -> RegistrationModel | None:
        return await self.get_by_id(session, clinic_id=clinic_id, registration_id=registration_id)

    async def find_active_by_session_and_patient(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        patient_id: UUID,
        exclude_registration_id: UUID | None = None,
    ) -> RegistrationModel | None:
        _ = session
        active_set = set(ACTIVE_REGISTRATION_STATUS_VALUES)
        return next(
            (
                r
                for r in self._state.registrations
                if r.clinic_id == clinic_id
                and r.session_id == session_id
                and r.patient_id == patient_id
                and r.status in active_set
                and (exclude_registration_id is None or r.id != exclude_registration_id)
            ),
            None,
        )

    async def count_active_by_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> int:
        _ = session
        active_set = set(ACTIVE_REGISTRATION_STATUS_VALUES)
        return sum(
            1
            for r in self._state.registrations
            if r.clinic_id == clinic_id and r.session_id == session_id and r.status in active_set
        )

    async def aggregate_counts_by_session_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_ids: Sequence[UUID],
    ) -> dict[UUID, SessionRegistrationAggregate]:
        _ = session
        unique_ids = list(set(session_ids))
        active_set = set(ACTIVE_REGISTRATION_STATUS_VALUES)
        unconsulted_set = set(UNCONSULTED_REGISTRATION_STATUS_VALUES)
        result: dict[UUID, SessionRegistrationAggregate] = {}
        for sid in unique_ids:
            regs = [
                r
                for r in self._state.registrations
                if r.clinic_id == clinic_id and r.session_id == sid
            ]
            result[sid] = SessionRegistrationAggregate(
                active_count=sum(1 for r in regs if r.status in active_set),
                pending_reschedule_count=sum(
                    1
                    for r in regs
                    if r.status == RegistrationStatus.SUSPENDED_PENDING_RESCHEDULE.value
                ),
                in_consultation_count=sum(
                    1 for r in regs if r.status == RegistrationStatus.IN_CONSULTATION.value
                ),
                completed_count=sum(
                    1 for r in regs if r.status == RegistrationStatus.COMPLETED.value
                ),
                pending_unconsulted_count=sum(1 for r in regs if r.status in unconsulted_set),
            )
        return result

    async def list_by_filters(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID | None = None,
        session_ids: Sequence[UUID] | None = None,
        patient_id: UUID | None = None,
        patient_ids: Sequence[UUID] | None = None,
        statuses: Sequence[RegistrationStatus] | None = None,
    ) -> list[RegistrationModel]:
        _ = session
        if session_ids is not None and not session_ids:
            return []
        if patient_ids is not None and not patient_ids:
            return []
        session_id_set = set(session_ids) if session_ids is not None else None
        patient_id_set = set(patient_ids) if patient_ids is not None else None
        status_set = {st.value for st in statuses} if statuses else None
        items = [
            r
            for r in self._state.registrations
            if r.clinic_id == clinic_id
            and (session_id is None or r.session_id == session_id)
            and (session_id_set is None or r.session_id in session_id_set)
            and (patient_id is None or r.patient_id == patient_id)
            and (patient_id_set is None or r.patient_id in patient_id_set)
            and (status_set is None or r.status in status_set)
        ]
        return sorted(items, key=lambda r: (r.queue_rank, r.sequence_no, r.created_at))

    async def list_unconsulted_for_suspension(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> list[RegistrationModel]:
        _ = session
        eligible = set(SUSPEND_ELIGIBLE_STATUS_VALUES)
        return sorted(
            [
                r
                for r in self._state.registrations
                if r.clinic_id == clinic_id and r.session_id == session_id and r.status in eligible
            ],
            key=lambda r: r.id,
        )

    async def get_completed_patient_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        patient_ids: Sequence[UUID],
        exclude_registration_id: UUID | None = None,
    ) -> set[UUID]:
        _ = session
        id_set = set(patient_ids)
        return {
            r.patient_id
            for r in self._state.registrations
            if r.clinic_id == clinic_id
            and r.patient_id in id_set
            and r.status == RegistrationStatus.COMPLETED.value
            and (exclude_registration_id is None or r.id != exclude_registration_id)
        }

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        patient_id: UUID,
        sequence_no: int,
        queue_rank: int,
        registration_type: str,
        status: str,
        appointment_time: time | None,
        is_overbooked: bool,
        notes: str | None,
        created_by_user_id: UUID | None,
        created_by_name_snapshot: str,
        checked_in_at: datetime | None,
        actual_practitioner_id: UUID | None = None,
        actual_practitioner_name_snapshot: str | None = None,
        actual_practitioner_role_snapshot: str | None = None,
        visit_type_snapshot: str | None = None,
        consultation_started_at: datetime | None = None,
        completed_at: datetime | None = None,
        coverage_type: str = CoverageType.SELF_PAY.value,
    ) -> RegistrationModel:
        _ = session
        now = datetime.now(UTC)
        model = RegistrationModel(
            id=uuid4(),
            clinic_id=clinic_id,
            session_id=session_id,
            patient_id=patient_id,
            sequence_no=sequence_no,
            queue_rank=queue_rank,
            registration_type=registration_type,
            status=status,
            appointment_time=appointment_time,
            is_overbooked=is_overbooked,
            notes=notes,
            actual_practitioner_id=actual_practitioner_id,
            actual_practitioner_name_snapshot=actual_practitioner_name_snapshot,
            actual_practitioner_role_snapshot=actual_practitioner_role_snapshot,
            visit_type_snapshot=visit_type_snapshot,
            coverage_type=coverage_type,
            created_by_user_id=created_by_user_id,
            created_by_name_snapshot=created_by_name_snapshot,
            checked_in_at=checked_in_at,
            consultation_started_at=consultation_started_at,
            completed_at=completed_at,
            suspended_at=None,
            cancelled_at=None,
            cancelled_by_user_id=None,
            cancelled_by_name_snapshot=None,
            cancel_reason=None,
            no_show_at=None,
            external_source_system=None,
            external_source_id=None,
            created_at=now,
            updated_at=now,
        )
        self._state.registrations.append(model)
        return model

    async def save_reschedule(
        self,
        session: AsyncSession,
        *,
        registration: RegistrationModel,
        target_session_id: UUID,
        new_sequence_no: int,
        new_queue_rank: int,
        new_registration_type: str,
        new_status: str,
        new_appointment_time: time | None,
        new_checked_in_at: datetime | None,
        is_overbooked: bool,
    ) -> RegistrationModel:
        _ = session
        registration.session_id = target_session_id
        registration.sequence_no = new_sequence_no
        registration.queue_rank = new_queue_rank
        registration.registration_type = new_registration_type
        registration.status = new_status
        registration.appointment_time = new_appointment_time
        registration.checked_in_at = new_checked_in_at
        registration.is_overbooked = is_overbooked
        registration.suspended_at = None
        registration.updated_at = datetime.now(UTC)
        return registration

    async def mark_cancelled(
        self,
        session: AsyncSession,
        *,
        registration: RegistrationModel,
        cancelled_by_user_id: UUID,
        cancelled_by_name_snapshot: str,
        cancel_reason: str | None,
    ) -> RegistrationModel:
        _ = session
        now = datetime.now(UTC)
        registration.status = RegistrationStatus.CANCELLED.value
        registration.cancelled_at = now
        registration.cancelled_by_user_id = cancelled_by_user_id
        registration.cancelled_by_name_snapshot = cancelled_by_name_snapshot
        registration.cancel_reason = cancel_reason
        registration.updated_at = now
        return registration

    async def mark_suspended_pending_reschedule(
        self,
        session: AsyncSession,
        *,
        registrations: Sequence[RegistrationModel],
    ) -> int:
        _ = session
        if not registrations:
            return 0
        now = datetime.now(UTC)
        for reg in registrations:
            reg.status = RegistrationStatus.SUSPENDED_PENDING_RESCHEDULE.value
            reg.suspended_at = now
            reg.updated_at = now
        return len(registrations)


class InMemoryRegistrationRescheduleLogRepository(RegistrationRescheduleLogRepository):
    def __init__(self, state: InMemoryDbState) -> None:
        self._state = state

    async def create(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
        from_session_id: UUID,
        from_sequence_no: int,
        from_status: str,
        from_session_summary_snapshot: str,
        to_session_id: UUID,
        to_sequence_no: int,
        to_status: str,
        to_session_summary_snapshot: str,
        is_overbooked: bool,
        reason: str | None,
        actor_user_id: UUID,
        actor_name_snapshot: str,
    ) -> RegistrationRescheduleLogModel:
        _ = session
        model = RegistrationRescheduleLogModel(
            id=uuid4(),
            clinic_id=clinic_id,
            registration_id=registration_id,
            from_session_id=from_session_id,
            from_sequence_no=from_sequence_no,
            from_status=from_status,
            from_session_summary_snapshot=from_session_summary_snapshot,
            to_session_id=to_session_id,
            to_sequence_no=to_sequence_no,
            to_status=to_status,
            to_session_summary_snapshot=to_session_summary_snapshot,
            is_overbooked=is_overbooked,
            reason=reason,
            actor_user_id=actor_user_id,
            actor_name_snapshot=actor_name_snapshot,
            created_at=datetime.now(UTC),
        )
        self._state.registration_reschedule_logs.append(model)
        return model

    async def list_by_registration_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
    ) -> list[RegistrationRescheduleLogModel]:
        _ = session
        items = [
            log
            for log in self._state.registration_reschedule_logs
            if log.clinic_id == clinic_id and log.registration_id == registration_id
        ]
        return sorted(items, key=lambda x: (x.created_at, x.id), reverse=True)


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
            user_repo = InMemoryUserRepository(self._memory_state)
            role_repo = InMemoryUserRoleRepository(self._memory_state)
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

    async def set_session_status(self, session_id: UUID, status: SessionStatus) -> None:
        """供測試驗證 CLOSED_FOR_NEW 狀態防衛（對齊 02_02/D-07）。"""
        if not self.is_real_db and self._memory_state is not None:
            for cs in self._memory_state.clinic_sessions:
                if cs.id == session_id:
                    cs.status = status.value
                    if status == SessionStatus.CLOSED_FOR_NEW:
                        cs.closed_at = datetime.now(UTC)
            return

        async with self._uow.transaction() as session:
            await session.execute(
                update(ClinicSessionModel)
                .where(ClinicSessionModel.id == session_id)
                .values(
                    status=status.value,
                    closed_at=datetime.now(UTC) if status == SessionStatus.CLOSED_FOR_NEW else None,
                )
            )

    async def set_registration_status(
        self,
        registration_id: UUID,
        status: RegistrationStatus,
        *,
        actual_practitioner_id: UUID | None = None,
        actual_practitioner_name: str | None = None,
        actual_practitioner_role: str | None = None,
    ) -> None:
        """供測試模擬 02_04 叫號進診間（IN_CONSULTATION）與完診（COMPLETED）狀態，驗證 TC-030/031/038 與收口。"""
        now = datetime.now(UTC)
        if not self.is_real_db and self._memory_state is not None:
            for reg in self._memory_state.registrations:
                if reg.id == registration_id:
                    reg.status = status.value
                    if actual_practitioner_id is not None:
                        reg.actual_practitioner_id = actual_practitioner_id
                    if actual_practitioner_name is not None:
                        reg.actual_practitioner_name_snapshot = actual_practitioner_name
                    if actual_practitioner_role is not None:
                        reg.actual_practitioner_role_snapshot = actual_practitioner_role
                    if status == RegistrationStatus.IN_CONSULTATION:
                        reg.consultation_started_at = now
                    elif status == RegistrationStatus.COMPLETED:
                        reg.completed_at = now
                    reg.updated_at = now
            return

        values: dict[str, object] = {"status": status.value, "updated_at": now}
        if actual_practitioner_id is not None:
            values["actual_practitioner_id"] = actual_practitioner_id
        if actual_practitioner_name is not None:
            values["actual_practitioner_name_snapshot"] = actual_practitioner_name
        if actual_practitioner_role is not None:
            values["actual_practitioner_role_snapshot"] = actual_practitioner_role
        if status == RegistrationStatus.IN_CONSULTATION:
            values["consultation_started_at"] = now
        elif status == RegistrationStatus.COMPLETED:
            values["completed_at"] = now
        async with self._uow.transaction(clinic_id=self.clinic_id) as session:
            await session.execute(
                update(RegistrationModel)
                .where(RegistrationModel.id == registration_id)
                .values(**values)
            )

    async def trigger_finalize_suspending_if_drained(
        self,
        session_id: UUID,
        *,
        actor_user_id: UUID,
        actor_name_snapshot: str,
    ) -> bool:
        """供測試驗證 SUSPENDING 診次最後一位看診中離診後自動收口轉 SUSPENDED 與釋放診間鎖（對齊 02_03/D-03）。"""
        from medhub_api.modules.audit.services.commands.audit_command_service import (
            AuditCommandService,
        )
        from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
            WriteAuditLogUseCase,
        )
        from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService

        if not self.is_real_db and self._memory_state is not None:
            reg_repo: RegistrationRepository = InMemoryRegistrationRepository(self._memory_state)
            log_repo: RegistrationRescheduleLogRepository = (
                InMemoryRegistrationRescheduleLogRepository(self._memory_state)
            )
            room_repo: ClinicRoomRepository = InMemoryClinicRoomRepository(self._memory_state)
            shift_repo: ShiftTemplateRepository = InMemoryShiftTemplateRepository(
                self._memory_state
            )
            weekly_repo: WeeklyScheduleTemplateRepository = (
                InMemoryWeeklyScheduleTemplateRepository(self._memory_state)
            )
            session_repo: ClinicSessionRepository = InMemoryClinicSessionRepository(
                self._memory_state
            )
            audit_repo: AuditRepository = InMemoryAuditRepository(self._memory_state)
            user_repo: UserRepository = InMemoryUserRepository(self._memory_state)
            role_repo: UserRoleRepository = InMemoryUserRoleRepository(self._memory_state)
            override_repo: UserPermissionOverrideRepository = (
                InMemoryUserPermissionOverrideRepository(self._memory_state)
            )
            cred_repo: UserCredentialRepository = InMemoryUserCredentialRepository(
                self._memory_state
            )
        else:
            reg_repo = RegistrationRepository()
            log_repo = RegistrationRescheduleLogRepository()
            room_repo = ClinicRoomRepository()
            shift_repo = ShiftTemplateRepository()
            weekly_repo = WeeklyScheduleTemplateRepository()
            session_repo = ClinicSessionRepository()
            audit_repo = AuditRepository()
            user_repo = UserRepository()
            role_repo = UserRoleRepository()
            override_repo = UserPermissionOverrideRepository()
            cred_repo = UserCredentialRepository()

        staff_query_service = StaffQueryService(
            uow=self._uow,
            user_repository=user_repo,
            user_role_repository=role_repo,
            user_permission_override_repository=override_repo,
            user_credential_repository=cred_repo,
        )
        schedule_command_service = ScheduleCommandService(
            room_repository=room_repo,
            shift_template_repository=shift_repo,
            weekly_template_repository=weekly_repo,
            session_repository=session_repo,
            staff_query_service=staff_query_service,
        )
        write_audit = WriteAuditLogUseCase(
            uow=self._uow,
            audit_command_service=AuditCommandService(audit_repository=audit_repo),
        )
        lifecycle_port = create_registration_session_lifecycle_port(
            registration_repository=reg_repo,
            reschedule_log_repository=log_repo,
        )
        finalize_session_uc = FinalizeSuspendingSessionUseCase(
            uow=self._uow,
            schedule_command_service=schedule_command_service,
            write_audit_log_use_case=write_audit,
            registration_lifecycle_port=lifecycle_port,
        )
        drain_uc = FinalizeSuspendingSessionIfDrainedUseCase(
            finalize_suspending_session_use_case=finalize_session_uc,
        )
        return await drain_uc.execute(
            clinic_id=self.clinic_id,
            session_id=session_id,
            actor_user_id=actor_user_id,
            actor_name_snapshot=actor_name_snapshot,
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
                    "TRUNCATE TABLE registration_reschedule_logs, registrations, "
                    "clinic_sessions, weekly_schedule_templates, "
                    "shift_templates, clinic_rooms, "
                    "patient_allergy_logs, patient_allergies, "
                    "patient_external_medications, patient_clinical_backgrounds, "
                    "patients, clinic_chart_sequences, "
                    "audit_logs, user_permission_overrides, "
                    "clinic_field_settings, user_credentials, user_roles, users, clinics "
                    "RESTART IDENTITY CASCADE"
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
    uow = InMemoryUnitOfWork(state)
    redis_fake = InMemoryAsyncRedis()

    clinic_repo = InMemoryClinicRepository(state)
    field_setting_repo = InMemoryClinicFieldSettingRepository(state)
    user_repo = InMemoryUserRepository(state)
    role_repo = InMemoryUserRoleRepository(state)
    cred_repo = InMemoryUserCredentialRepository(state)
    override_repo = InMemoryUserPermissionOverrideRepository(state)
    audit_repo = InMemoryAuditRepository(state)
    chart_seq_repo = InMemoryClinicChartSequenceRepository(state)
    patient_repo = InMemoryPatientRepository(state)
    clinical_bg_repo = InMemoryPatientClinicalBackgroundRepository(state)
    allergy_repo = InMemoryPatientAllergyRepository(state)
    room_repo = InMemoryClinicRoomRepository(state)
    shift_template_repo = InMemoryShiftTemplateRepository(state)
    weekly_template_repo = InMemoryWeeklyScheduleTemplateRepository(state)
    session_repo = InMemoryClinicSessionRepository(state)
    registration_repo = InMemoryRegistrationRepository(state)
    reschedule_log_repo = InMemoryRegistrationRescheduleLogRepository(state)

    password_hasher = PasswordHasher()
    async with uow.transaction() as session:
        clinic = await clinic_repo.create(
            session,
            name="MedHub Demo Clinic",
            address="台北市大安區仁愛路四段 100 號",
            phone="02-2700-1000",
            default_locale=Locale.ZH_TW.value,
        )
        await field_setting_repo.ensure_defaults_for_clinic(session, clinic_id=clinic.id)
        await chart_seq_repo.ensure_for_clinic(session, clinic_id=clinic.id)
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
    app.state.session_registration_lifecycle_port = create_registration_session_lifecycle_port(
        registration_repository=registration_repo,
        reschedule_log_repository=reschedule_log_repo,
    )

    app.dependency_overrides[get_clinic_repository] = lambda: clinic_repo
    app.dependency_overrides[get_clinic_field_setting_repository] = lambda: field_setting_repo
    app.dependency_overrides[get_user_repository] = lambda: user_repo
    app.dependency_overrides[get_user_role_repository] = lambda: role_repo
    app.dependency_overrides[get_user_credential_repository] = lambda: cred_repo
    app.dependency_overrides[get_user_permission_override_repository] = lambda: override_repo
    app.dependency_overrides[get_audit_repository] = lambda: audit_repo
    app.dependency_overrides[get_clinic_chart_sequence_repository] = lambda: chart_seq_repo
    app.dependency_overrides[get_patient_repository] = lambda: patient_repo
    app.dependency_overrides[get_patient_clinical_background_repository] = lambda: clinical_bg_repo
    app.dependency_overrides[get_patient_allergy_repository] = lambda: allergy_repo
    app.dependency_overrides[get_clinic_room_repository] = lambda: room_repo
    app.dependency_overrides[get_shift_template_repository] = lambda: shift_template_repo
    app.dependency_overrides[get_weekly_schedule_template_repository] = lambda: weekly_template_repo
    app.dependency_overrides[get_clinic_session_repository] = lambda: session_repo
    app.dependency_overrides[get_registration_repository] = lambda: registration_repo
    app.dependency_overrides[get_registration_reschedule_log_repository] = lambda: (
        reschedule_log_repo
    )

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
