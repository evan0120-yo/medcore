from uuid import UUID

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    PATIENT_CLINICAL_BACKGROUND_FIELD_KEYS,
)
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.patient.dto.patient_clinical_background_dto import (
    PatientClinicalBackgroundResponseDto,
)
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService


class GetPatientClinicalBackgroundQueryUseCase:
    """查詢單一病人初診健康背景與多筆他院用藥（API #9，對齊 02_01/D-02）。"""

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
    ) -> PatientClinicalBackgroundResponseDto:
        # 1. 防衛性檢查診所隔離上下文（缺漏 clinic_id 一律拒回 403）
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        async with self._uow.read_session(clinic_id=auth_context.clinic_id) as session:
            # 2. 驗本診所病人存在（404）並載入 1:1 健康背景與本院 1:N 他院用藥子表
            background_dto = await self._patient_query_service.get_clinical_background(
                clinic_id=auth_context.clinic_id,
                patient_id=patient_id,
                field_settings=[],
                session=session,
            )

            # 3. 跨查本診所健康背景 5 欄最新顯示／必填規則
            clinic_settings = await self._clinic_query_service.get_field_settings(
                auth_context.clinic_id,
                session=session,
            )
            clinical_rules = [
                item
                for item in clinic_settings.patient_fields
                if item.field_key in PATIENT_CLINICAL_BACKGROUND_FIELD_KEYS
            ]

        # 4. 回傳初診健康背景與他院用藥回應 DTO
        return background_dto.model_copy(update={"field_settings": clinical_rules})
