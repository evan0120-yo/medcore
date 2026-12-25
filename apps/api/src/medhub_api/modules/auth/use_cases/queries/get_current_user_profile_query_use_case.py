from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.locale import Locale
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.auth.dto.auth_dto import CurrentUserResponseDto
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class GetCurrentUserProfileQueryUseCase:
    """取得目前登入者完整資訊、語系優先序（effectiveLocale）與綁卡末 4 碼提示（對齊 D-22）。"""

    def __init__(
        self,
        clinic_query_service: ClinicQueryService,
        staff_query_service: StaffQueryService,
    ) -> None:
        self._clinic_query_service = clinic_query_service
        self._staff_query_service = staff_query_service

    async def execute(self, auth_context: AuthContext) -> CurrentUserResponseDto:
        # 1. 查詢診所預設語系與顯示名稱（平台帳號亦以預設單診所語系作保底）
        clinic_name: str | None = None
        clinic_default_locale = Locale.ZH_TW
        if auth_context.account_scope == AccountScope.CLINIC and auth_context.clinic_id is not None:
            clinic = await self._clinic_query_service.get_by_id(auth_context.clinic_id)
            if clinic is not None:
                clinic_name = clinic.name
                clinic_default_locale = clinic.default_locale
        else:
            try:
                default_clinic = await self._clinic_query_service.get_default_clinic()
                clinic_default_locale = default_clinic.default_locale
            except Exception:
                clinic_default_locale = Locale.ZH_TW

        # 2. 查詢員工卡綁定狀態與末 4 碼提示，及個人基本擴充欄位（絕不揭露原始卡號）
        badge_summary = await self._staff_query_service.get_badge_summary_for_user(
            auth_context.user_id
        )
        user_snapshot = await self._staff_query_service.find_auth_snapshot_by_id(
            auth_context.user_id
        )

        # 3. 統一計算語系優先序：個人偏好 > 診所預設
        effective_locale = auth_context.preferred_locale or clinic_default_locale

        return CurrentUserResponseDto(
            id=auth_context.user_id,
            account_scope=auth_context.account_scope,
            clinic_id=auth_context.clinic_id,
            clinic_name=clinic_name,
            email=auth_context.email,
            display_name=auth_context.display_name,
            roles=sorted(auth_context.roles, key=lambda r: r.value),
            permissions=sorted(auth_context.permissions, key=lambda p: p.value),
            must_change_password=auth_context.must_change_password,
            preferred_locale=auth_context.preferred_locale,
            clinic_default_locale=clinic_default_locale,
            effective_locale=effective_locale,
            has_bound_badge=badge_summary.has_bound_badge,
            badge_display_hint=badge_summary.badge_display_hint,
            is_using_rescue_channel=auth_context.used_rescue_channel,
            medical_license_number=(
                user_snapshot.medical_license_number if user_snapshot is not None else None
            ),
            controlled_drug_license_number=(
                user_snapshot.controlled_drug_license_number if user_snapshot is not None else None
            ),
            job_title=user_snapshot.job_title if user_snapshot is not None else None,
            employee_code=user_snapshot.employee_code if user_snapshot is not None else None,
            phone=user_snapshot.phone if user_snapshot is not None else None,
        )
