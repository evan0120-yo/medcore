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
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.patient.dto.patient_dto import (
    PatientDetailResponseDto,
    UpdatePatientRequestDto,
)
from medhub_api.modules.patient.services.commands.patient_command_service import (
    PatientCommandService,
)


class UpdatePatientUseCase:
    """編輯既有病人行政基本資料流程（API #8；病歷號終身唯讀不變、不設刪除端點，對齊 02_01/D-03）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_query_service: ClinicQueryService,
        patient_command_service: PatientCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._clinic_query_service = clinic_query_service
        self._patient_command_service = patient_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        patient_id: UUID,
        payload: UpdatePatientRequestDto,
    ) -> PatientDetailResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 查詢本診所現行 PATIENT 欄位規則
        clinic_settings = await self._clinic_query_service.get_field_settings(
            auth_context.clinic_id
        )

        # 2. 驗證法定核心 3 欄、動態行政 5 欄必填、電話與證件格式
        normalized = self._patient_command_service.normalize_and_validate_input(
            payload,
            clinic_settings.patient_fields,
        )

        # 3. 開啟單一 UnitOfWork 交易：查病人（404）、驗 E1 證件唯一（排除自己）並更新行政資料（不動 chart_no）
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            (
                detail_dto,
                before_data,
                after_data,
            ) = await self._patient_command_service.update_patient(
                session,
                clinic_id=auth_context.clinic_id,
                patient_id=patient_id,
                normalized=normalized,
                auth_context=auth_context,
                field_settings=clinic_settings.patient_fields,
            )

            # 4. 同交易寫入 PATIENT_UPDATED 安全稽核（僅記行政前後值，不含臨床細節）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.PATIENT_UPDATED,
                    target_type="PATIENT",
                    target_id=detail_dto.id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                    metadata={"chartNo": detail_dto.chart_no},
                ),
                existing_session=session,
            )

        # 5. 提交交易並回傳 200 最新 PatientDetailResponseDto
        return detail_dto
