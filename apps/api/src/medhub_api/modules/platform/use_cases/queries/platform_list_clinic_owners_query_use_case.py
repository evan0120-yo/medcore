from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.platform.dto.platform_dto import PlatformClinicOwnerListResponseDto
from medhub_api.modules.platform.services.queries.platform_query_service import PlatformQueryService
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class PlatformListClinicOwnersQueryUseCase:
    """查詢診所登入模式摘要與 CLINIC_OWNER 清單（嚴禁露出一般員工，對齊 D-29）。"""

    def __init__(
        self,
        clinic_query_service: ClinicQueryService,
        staff_query_service: StaffQueryService,
        platform_query_service: PlatformQueryService,
    ) -> None:
        self._clinic_query_service = clinic_query_service
        self._staff_query_service = staff_query_service
        self._platform_query_service = platform_query_service

    async def execute(self) -> PlatformClinicOwnerListResponseDto:
        # 1. 查詢預設單診所主檔與雙軌登入政策摘要
        clinic = await self._clinic_query_service.get_default_clinic()

        # 2. 僅查詢本診所具 CLINIC_OWNER 角色之帳號與綁卡末 4 碼提示
        owners = await self._staff_query_service.list_clinic_owners(clinic_id=clinic.id)

        # 3. 轉換為 PlatformClinicOwnerListResponseDto 回傳
        return self._platform_query_service.build_clinic_owner_list_response(
            clinic=clinic,
            owners=owners,
        )
