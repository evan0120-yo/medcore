from uuid import UUID

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.patient.dto.patient_allergy_dto import PatientAllergyDetailResponseDto
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService


class GetPatientAllergiesQueryUseCase:
    """點擊防窺 ⚠️ 展開過敏史、重大註記與專屬異動留痕查詢流程（API #11，對齊 02_01/D-06、D-07）。"""

    def __init__(self, patient_query_service: PatientQueryService) -> None:
        self._patient_query_service = patient_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        patient_id: UUID,
    ) -> PatientAllergyDetailResponseDto:
        # 1. 防衛性檢查診所隔離上下文（缺漏 clinic_id 一律拒回 403）
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 依目前登入者語意化能力判斷是否具備 ALLERGY_EDIT，查詢並回傳過敏明細與留痕
        can_edit = Permission.ALLERGY_EDIT in auth_context.permissions
        return await self._patient_query_service.get_allergy_detail(
            clinic_id=auth_context.clinic_id,
            patient_id=patient_id,
            can_edit=can_edit,
        )
