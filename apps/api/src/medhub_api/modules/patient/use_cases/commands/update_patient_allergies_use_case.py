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
from medhub_api.modules.patient.dto.patient_allergy_dto import (
    PatientAllergyDetailResponseDto,
    UpdatePatientAllergiesRequestDto,
)
from medhub_api.modules.patient.services.commands.patient_allergy_command_service import (
    PatientAllergyCommandService,
)


class UpdatePatientAllergiesUseCase:
    """直接維護防窺過敏史三態、軟解除過敏項與重大臨床註記流程（1:1 對齊 02_01 開發文件流程 3、API #12）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        allergy_command_service: PatientAllergyCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._allergy_command_service = allergy_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        patient_id: UUID,
        payload: UpdatePatientAllergiesRequestDto,
    ) -> PatientAllergyDetailResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 驗證三態與項目一致性並正規化輸入（HAS_ALLERGY 至少 1 筆；NKDA/NOT_ASSESSED 禁傳有效項）
        normalized = self._allergy_command_service.validate_and_normalize(payload)

        # 2. 開啟單一 UnitOfWork 交易：更新三態／重大註記、增改或軟解除過敏項（REMOVED）並寫入專屬 patient_allergy_logs
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            (
                result_dto,
                safe_before,
                safe_after,
                chart_no,
            ) = await self._allergy_command_service.update_allergies(
                session,
                clinic_id=auth_context.clinic_id,
                patient_id=patient_id,
                normalized=normalized,
                auth_context=auth_context,
            )

            # 3. 同交易寫入全域 audit_logs（僅記隱私安全摘要，嚴禁寫入藥物或懷孕明文防行政稽核旁路窺視）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.PATIENT_ALLERGY_UPDATED,
                    target_type="PATIENT",
                    target_id=patient_id,
                    target_is_clinic_owner=False,
                    before_data=safe_before,
                    after_data=safe_after,
                    metadata={"chartNo": chart_no},
                ),
                existing_session=session,
            )

        # 4. 提交交易並回傳最新 PatientAllergyDetailResponseDto
        return result_dto
