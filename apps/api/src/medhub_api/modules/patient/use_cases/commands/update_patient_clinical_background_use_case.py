from uuid import UUID

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.clinic.enums.clinic_field_enums import (
    PATIENT_CLINICAL_BACKGROUND_FIELD_KEYS,
)
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.patient.dto.patient_clinical_background_dto import (
    PatientClinicalBackgroundResponseDto,
    UpdatePatientClinicalBackgroundRequestDto,
)
from medhub_api.modules.patient.services.commands.patient_clinical_background_command_service import (
    PatientClinicalBackgroundCommandService,
)


class UpdatePatientClinicalBackgroundUseCase:
    """更新病人初診健康背景與多筆他院用藥流程（1:1 對齊 02_01 開發文件流程 2、API #10）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_query_service: ClinicQueryService,
        clinical_background_command_service: PatientClinicalBackgroundCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._clinic_query_service = clinic_query_service
        self._clinical_background_command_service = clinical_background_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        patient_id: UUID,
        payload: UpdatePatientClinicalBackgroundRequestDto,
    ) -> PatientClinicalBackgroundResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 跨查本診所現行健康背景 5 欄顯示／必填規則
        clinic_settings = await self._clinic_query_service.get_field_settings(
            auth_context.clinic_id
        )
        clinical_rules = [
            item
            for item in clinic_settings.patient_fields
            if item.field_key in PATIENT_CLINICAL_BACKGROUND_FIELD_KEYS
        ]

        # 2. 正規化 4 文本欄與他院用藥清單，並依現行欄位規則檢核必填
        normalized = self._clinical_background_command_service.normalize_and_validate(
            payload,
            clinical_rules,
        )

        # 3. 開啟單一 UnitOfWork 交易：驗病人存在（404）→ Upsert 健康背景並同步他院用藥（軟停用舊項）
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            (
                result_dto,
                safe_before,
                safe_after,
                chart_no,
            ) = await self._clinical_background_command_service.upsert_clinical_background(
                session,
                clinic_id=auth_context.clinic_id,
                patient_id=patient_id,
                normalized=normalized,
                auth_context=auth_context,
                clinical_field_settings=clinical_rules,
            )

            # 4. 同交易寫入 PATIENT_CLINICAL_BACKGROUND_UPDATED 安全稽核（僅記隱私安全摘要，絕不曝病史明文）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.PATIENT_CLINICAL_BACKGROUND_UPDATED,
                    target_type="PATIENT",
                    target_id=patient_id,
                    target_is_clinic_owner=False,
                    before_data=safe_before,
                    after_data=safe_after,
                    metadata={"chartNo": chart_no},
                ),
                existing_session=session,
            )

        # 5. 提交交易並回傳最新 PatientClinicalBackgroundResponseDto
        return result_dto
