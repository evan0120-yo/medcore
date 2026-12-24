from medhub_api.modules.clinic.dto.clinic_summary_dto import ClinicSummaryDto
from medhub_api.modules.platform.dto.platform_dto import (
    PlatformClinicOwnerItemDto,
    PlatformClinicOwnerListResponseDto,
)
from medhub_api.modules.staff.dto.staff_dto import ClinicOwnerSummaryDto


def to_owner_item_dto(summary: ClinicOwnerSummaryDto) -> PlatformClinicOwnerItemDto:
    return PlatformClinicOwnerItemDto(
        id=summary.id,
        email=summary.email,
        display_name=summary.display_name,
        is_active=summary.is_active,
        must_change_password=summary.must_change_password,
        has_bound_badge=summary.has_bound_badge,
        badge_display_hint=summary.badge_display_hint,
        password_rescue_expires_at=summary.password_rescue_expires_at,
        created_at=summary.created_at,
    )


class PlatformQueryService:
    """平台專區資料投影服務（嚴格收斂於診所登入模式摘要與 CLINIC_OWNER 清單）。"""

    def build_clinic_owner_list_response(
        self,
        *,
        clinic: ClinicSummaryDto,
        owners: list[ClinicOwnerSummaryDto],
    ) -> PlatformClinicOwnerListResponseDto:
        return PlatformClinicOwnerListResponseDto(
            clinic_id=clinic.id,
            clinic_name=clinic.name,
            allow_password_login=clinic.allow_password_login,
            allow_badge_login=clinic.allow_badge_login,
            owners=[to_owner_item_dto(owner) for owner in owners],
        )
