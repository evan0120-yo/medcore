from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.modules.clinic.models.clinic_model import ClinicModel


class ClinicRepository:
    """診所資料表純存取層（不含業務邏輯、不自行 commit）。"""

    async def get_default_clinic(self, session: AsyncSession) -> ClinicModel | None:
        """取得 Phase 1 單診所預設主檔（依建立時間取最早一筆）。"""
        stmt = select(ClinicModel).order_by(ClinicModel.created_at.asc()).limit(1)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, session: AsyncSession, clinic_id: UUID) -> ClinicModel | None:
        """依主鍵查詢診所主檔。"""
        stmt = select(ClinicModel).where(ClinicModel.id == clinic_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id_for_update(
        self, session: AsyncSession, clinic_id: UUID
    ) -> ClinicModel | None:
        """以 PostgreSQL SELECT ... FOR UPDATE 取得診所主檔排他行鎖（對齊 01_03/D-06）。"""
        stmt = select(ClinicModel).where(ClinicModel.id == clinic_id).with_for_update()
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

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
        """建立單診所主檔（由部署初始化腳本或交易 UseCase 呼叫）。"""
        clinic = ClinicModel(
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
        )
        session.add(clinic)
        await session.flush()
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
        """更新診所基本資料與預置擴充欄位（含診所預設語系）。"""
        clinic.name = name
        clinic.address = address
        clinic.phone = phone
        clinic.default_locale = default_locale
        clinic.responsible_doctor_name = responsible_doctor_name
        clinic.institution_code = institution_code
        clinic.specialty = specialty
        clinic.practice_license_number = practice_license_number
        clinic.updated_at = datetime.now(UTC)
        await session.flush()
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
        """更新診所高權限政策開關（登入方式、門診狀態機模式與醫師覆寫 Vital Signs 開關）。"""
        clinic.allow_password_login = allow_password_login
        clinic.allow_badge_login = allow_badge_login
        if outpatient_workflow_mode is not None:
            clinic.outpatient_workflow_mode = outpatient_workflow_mode
        if allow_doctor_edit_vital_signs is not None:
            clinic.allow_doctor_edit_vital_signs = allow_doctor_edit_vital_signs
        clinic.updated_at = datetime.now(UTC)
        await session.flush()
        return clinic
