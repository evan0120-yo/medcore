from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.patient.dto.patient_dto import PatientListResponseDto
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService


class ListPatientsQueryUseCase:
    """病人五條件模糊快查與分頁列表查詢流程（API #5，對齊 02_01/D-10）。"""

    def __init__(self, patient_query_service: PatientQueryService) -> None:
        self._patient_query_service = patient_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        keyword: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PatientListResponseDto:
        # 1. 防衛性檢查診所隔離上下文（缺漏 clinic_id 一律拒回 403）
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 執行五條件（姓名／電話／證件號／生日／病歷號）模糊快查與分頁並回傳防窺摘要
        return await self._patient_query_service.list_patients(
            clinic_id=auth_context.clinic_id,
            keyword=keyword,
            page=page,
            page_size=page_size,
        )
