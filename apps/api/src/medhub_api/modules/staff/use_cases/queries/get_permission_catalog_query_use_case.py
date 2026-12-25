from medhub_api.modules.staff.dto.staff_management_dto import PermissionCatalogResponseDto
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class GetPermissionCatalogQueryUseCase:
    """查詢後端單一權威 Hybrid RBAC 24 項權限目錄與 6 角色預設映射（API #7，對齊 D-08）。"""

    def __init__(self, staff_query_service: StaffQueryService) -> None:
        self._staff_query_service = staff_query_service

    async def execute(self) -> PermissionCatalogResponseDto:
        # 1. 讀取單一權威 PermissionCatalog 並回傳完整 24 項權限與角色預設映射
        return self._staff_query_service.get_permission_catalog()
