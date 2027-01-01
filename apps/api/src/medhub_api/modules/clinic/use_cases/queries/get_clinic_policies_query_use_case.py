from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.clinic.dto.clinic_settings_dto import ClinicPoliciesResponseDto
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class GetClinicPoliciesQueryUseCase:
    """查詢高權限登入政策開關與防鎖死安全指標（API #5，僅負責人可讀）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_query_service: ClinicQueryService,
        staff_query_service: StaffQueryService,
    ) -> None:
        self._uow = uow
        self._clinic_query_service = clinic_query_service
        self._staff_query_service = staff_query_service

    async def execute(self, auth_context: AuthContext) -> ClinicPoliciesResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        async with self._uow.read_session(clinic_id=auth_context.clinic_id) as session:
            # 1. 讀取本診所登入政策開關快照
            policy = await self._clinic_query_service.get_policy_snapshot(
                auth_context.clinic_id,
                session=session,
            )

            # 2. 跨 Boundary 查詢有效診所負責人人數與已綁員工卡有效負責人人數（E4 指標）
            active_owner_count = await self._staff_query_service.count_active_owners(
                auth_context.clinic_id,
                session=session,
            )
            active_badged_owner_count = await self._staff_query_service.count_active_badged_owners(
                auth_context.clinic_id,
                session=session,
            )

        # 3. 組裝並回傳高權限政策回應 DTO（含 2 項門診／臨床政策開關）
        return ClinicPoliciesResponseDto(
            allow_password_login=policy.allow_password_login,
            allow_badge_login=policy.allow_badge_login,
            outpatient_workflow_mode=policy.outpatient_workflow_mode,
            allow_doctor_edit_vital_signs=policy.allow_doctor_edit_vital_signs,
            active_owner_count=active_owner_count,
            active_badged_owner_count=active_badged_owner_count,
            updated_at=policy.updated_at,
        )
