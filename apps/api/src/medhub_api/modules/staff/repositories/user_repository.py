from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.modules.staff.enums.credential_type import CredentialType
from medhub_api.modules.staff.models.user_credential_model import UserCredentialModel
from medhub_api.modules.staff.models.user_model import UserModel
from medhub_api.modules.staff.models.user_role_model import UserRoleModel


class UserRepository:
    """users 資料表純存取層（嚴禁硬刪除、不自行 commit）。"""

    async def get_by_id(self, session: AsyncSession, user_id: UUID) -> UserModel | None:
        stmt = select(UserModel).where(UserModel.id == user_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_clinic_user_by_id(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_id: UUID,
    ) -> UserModel | None:
        """嚴格依 clinic_id 與 CLINIC Scope 查詢本診所帳號（跨診所或 PLATFORM 一律查無）。"""
        stmt = select(UserModel).where(
            UserModel.id == user_id,
            UserModel.account_scope == AccountScope.CLINIC.value,
            UserModel.clinic_id == clinic_id,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_clinic_and_email(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        normalized_email: str,
    ) -> UserModel | None:
        stmt = select(UserModel).where(
            UserModel.account_scope == AccountScope.CLINIC.value,
            UserModel.clinic_id == clinic_id,
            UserModel.email == normalized_email,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_platform_by_email(
        self,
        session: AsyncSession,
        *,
        normalized_email: str,
    ) -> UserModel | None:
        stmt = select(UserModel).where(
            UserModel.account_scope == AccountScope.PLATFORM.value,
            UserModel.email == normalized_email,
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def has_any_platform_admin(self, session: AsyncSession) -> bool:
        stmt = (
            select(UserModel.id)
            .where(UserModel.account_scope == AccountScope.PLATFORM.value)
            .limit(1)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def list_clinic_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[UserModel]:
        """嚴格僅查詢指定診所中具備 CLINIC_OWNER 角色之帳號（對齊 01_02/D-29）。"""
        stmt = (
            select(UserModel)
            .join(UserRoleModel, UserRoleModel.user_id == UserModel.id)
            .where(
                UserModel.account_scope == AccountScope.CLINIC.value,
                UserModel.clinic_id == clinic_id,
                UserRoleModel.role == ClinicRole.CLINIC_OWNER.value,
            )
            .order_by(UserModel.created_at.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_active_clinic_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[UserModel]:
        """查詢指定診所全部有效（is_active=True）之 CLINIC_OWNER 帳號。"""
        stmt = (
            select(UserModel)
            .join(UserRoleModel, UserRoleModel.user_id == UserModel.id)
            .where(
                UserModel.account_scope == AccountScope.CLINIC.value,
                UserModel.clinic_id == clinic_id,
                UserModel.is_active.is_(True),
                UserRoleModel.role == ClinicRole.CLINIC_OWNER.value,
            )
            .order_by(UserModel.created_at.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_active_clinic_users(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[UserModel]:
        """查詢指定診所全部啟用中之 CLINIC 員工（供能力驅動之可開診主診人員篩選，對齊 02_02/D-04）。"""
        stmt = (
            select(UserModel)
            .where(
                UserModel.account_scope == AccountScope.CLINIC.value,
                UserModel.clinic_id == clinic_id,
                UserModel.is_active.is_(True),
            )
            .order_by(UserModel.created_at.asc(), UserModel.id.asc())
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def list_clinic_users_by_ids(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        user_ids: list[UUID],
    ) -> list[UserModel]:
        """依 ID 清單批次查詢本診所員工（含已停用帳號，供週表範本顯示名稱與失格警示）。"""
        if not user_ids:
            return []
        stmt = select(UserModel).where(
            UserModel.account_scope == AccountScope.CLINIC.value,
            UserModel.clinic_id == clinic_id,
            UserModel.id.in_(user_ids),
        )
        result = await session.execute(stmt)
        return list(result.scalars().all())

    async def count_active_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> int:
        """計算指定診所中有效 CLINIC_OWNER 總人數（供 E1 與高權限政策指標使用）。"""
        stmt = (
            select(func.count(func.distinct(UserModel.id)))
            .join(UserRoleModel, UserRoleModel.user_id == UserModel.id)
            .where(
                UserModel.account_scope == AccountScope.CLINIC.value,
                UserModel.clinic_id == clinic_id,
                UserModel.is_active.is_(True),
                UserRoleModel.role == ClinicRole.CLINIC_OWNER.value,
            )
        )
        result = await session.execute(stmt)
        return int(result.scalar_one())

    async def count_active_badged_owners(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> int:
        """計算指定診所中有效且已綁員工卡之 CLINIC_OWNER 人數（供 E4 / E5 檢核）。"""
        stmt = (
            select(func.count(func.distinct(UserModel.id)))
            .join(UserRoleModel, UserRoleModel.user_id == UserModel.id)
            .join(UserCredentialModel, UserCredentialModel.user_id == UserModel.id)
            .where(
                UserModel.account_scope == AccountScope.CLINIC.value,
                UserModel.clinic_id == clinic_id,
                UserModel.is_active.is_(True),
                UserRoleModel.role == ClinicRole.CLINIC_OWNER.value,
                UserCredentialModel.credential_type == CredentialType.STAFF_BADGE.value,
            )
        )
        result = await session.execute(stmt)
        return int(result.scalar_one())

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
        """分頁搜尋指定診所之 CLINIC 帳號（對齊 API #8）。"""
        conditions: list[ColumnElement[bool]] = [
            UserModel.account_scope == AccountScope.CLINIC.value,
            UserModel.clinic_id == clinic_id,
        ]
        if keyword is not None and keyword.strip():
            like_pattern = f"%{keyword.strip()}%"
            conditions.append(
                or_(
                    UserModel.display_name.ilike(like_pattern),
                    UserModel.email.ilike(like_pattern),
                    UserModel.employee_code.ilike(like_pattern),
                )
            )
        if role is not None:
            role_exists = exists(
                select(UserRoleModel.id).where(
                    UserRoleModel.user_id == UserModel.id,
                    UserRoleModel.role == role.value,
                )
            )
            conditions.append(role_exists)
        if is_active is not None:
            conditions.append(UserModel.is_active.is_(is_active))
        if has_bound_badge is not None:
            badge_exists = exists(
                select(UserCredentialModel.id).where(
                    UserCredentialModel.user_id == UserModel.id,
                    UserCredentialModel.credential_type == CredentialType.STAFF_BADGE.value,
                )
            )
            conditions.append(badge_exists if has_bound_badge else ~badge_exists)

        count_stmt = select(func.count(UserModel.id)).where(*conditions)
        total_result = await session.execute(count_stmt)
        total = int(total_result.scalar_one())

        offset = (page - 1) * page_size
        items_stmt = (
            select(UserModel)
            .where(*conditions)
            .order_by(UserModel.created_at.asc(), UserModel.id.asc())
            .offset(offset)
            .limit(page_size)
        )
        items_result = await session.execute(items_stmt)
        return list(items_result.scalars().all()), total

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
        user = UserModel(
            account_scope=account_scope.value,
            clinic_id=clinic_id,
            email=normalized_email,
            display_name=display_name,
            password_hash=password_hash,
            must_change_password=must_change_password,
            preferred_locale=preferred_locale,
            medical_license_number=medical_license_number,
            controlled_drug_license_number=controlled_drug_license_number,
            job_title=job_title,
            employee_code=employee_code,
            phone=phone,
            notes=notes,
            is_active=is_active,
        )
        session.add(user)
        await session.flush()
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
        """更新員工基本與 6 個預置擴充欄位。"""
        user.email = normalized_email
        user.display_name = display_name
        user.medical_license_number = medical_license_number
        user.controlled_drug_license_number = controlled_drug_license_number
        user.job_title = job_title
        user.employee_code = employee_code
        user.phone = phone
        user.notes = notes
        user.updated_at = datetime.now(UTC)
        await session.flush()
        return user

    async def set_active(
        self,
        session: AsyncSession,
        *,
        user: UserModel,
        is_active: bool,
    ) -> UserModel:
        """停用或重新啟用帳號（嚴禁硬刪除）。"""
        user.is_active = is_active
        user.updated_at = datetime.now(UTC)
        await session.flush()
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
        user.password_hash = password_hash
        user.must_change_password = must_change_password
        if update_rescue_expiry:
            user.password_rescue_expires_at = password_rescue_expires_at
        user.updated_at = datetime.now(UTC)
        await session.flush()
        return user

    async def update_preferred_locale(
        self,
        session: AsyncSession,
        *,
        user: UserModel,
        preferred_locale: str,
    ) -> UserModel:
        user.preferred_locale = preferred_locale
        user.updated_at = datetime.now(UTC)
        await session.flush()
        return user
