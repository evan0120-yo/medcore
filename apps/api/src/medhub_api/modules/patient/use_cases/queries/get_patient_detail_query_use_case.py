from uuid import UUID

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.patient.dto.patient_dto import PatientDetailResponseDto
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService


class GetPatientDetailQueryUseCase:
    """單一病人行政詳情與防窺摘要查詢流程（API #6，對齊 02_01/D-06、D-07、D-08）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        patient_query_service: PatientQueryService,
        clinic_query_service: ClinicQueryService,
    ) -> None:
        self._uow = uow
        self._patient_query_service = patient_query_service
        self._clinic_query_service = clinic_query_service

    async def execute(
        self,
        auth_context: AuthContext,
        patient_id: UUID,
    ) -> PatientDetailResponseDto:
        # 1. 防衛性檢查診所隔離上下文（缺漏 clinic_id 一律拒回 403）
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        async with self._uow.read_session(clinic_id=auth_context.clinic_id) as session:
            # 2. 查詢本診所目標病人（跨診所或查無一律拋 404 RESOURCE_NOT_FOUND 隱藏存在性）
            detail = await self._patient_query_service.get_patient_by_id(
                clinic_id=auth_context.clinic_id,
                patient_id=patient_id,
                auth_context=auth_context,
                field_settings=[],
                session=session,
            )

            # 3. 跨 Boundary 查詢本診所現行 PATIENT 欄位顯示／必填規則供前端詳情表單渲染
            clinic_settings = await self._clinic_query_service.get_field_settings(
                auth_context.clinic_id,
                session=session,
            )

        # 4. 回傳含防窺 hasClinicalAlert 與語意化能力旗標之行政詳情 DTO（絕無過敏明文）
        return detail.model_copy(update={"field_settings": clinic_settings.patient_fields})
