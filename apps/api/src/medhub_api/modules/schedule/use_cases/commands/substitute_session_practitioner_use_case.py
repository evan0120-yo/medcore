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
from medhub_api.modules.schedule.dto.schedule_dto import (
    ClinicSessionMutationResponseDto,
    SubstituteSessionPractitionerRequestDto,
)
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    NoOpSessionRegistrationLifecyclePort,
    SessionRegistrationLifecyclePort,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)


class SubstituteSessionPractitionerUseCase:
    """整診代診流程（更換當班主診人員快照並透過 Port 統計未看診自然連動筆數 TC-030，對齊 02_02 API #17、02_03 API #1）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        schedule_command_service: ScheduleCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
        registration_lifecycle_port: SessionRegistrationLifecyclePort | None = None,
    ) -> None:
        self._uow = uow
        self._schedule_command_service = schedule_command_service
        self._write_audit_log_use_case = write_audit_log_use_case
        self._registration_lifecycle_port: SessionRegistrationLifecyclePort = (
            registration_lifecycle_port or NoOpSessionRegistrationLifecyclePort()
        )

    async def execute(
        self,
        auth_context: AuthContext,
        session_id: UUID,
        payload: SubstituteSessionPractitionerRequestDto,
    ) -> ClinicSessionMutationResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 開啟單一 UnitOfWork 交易：驗證 OPEN 與新主診資格、更新當班主診並回報跨診間軟提示
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            (
                result_dto,
                before_data,
                after_data,
            ) = await self._schedule_command_service.substitute_practitioner(
                session,
                clinic_id=auth_context.clinic_id,
                session_id=session_id,
                payload=payload,
            )

            # 3. 透過 Port 同交易查詢本診次未看診掛號數（不改寫 registrations，未看診自動動態連動 TC-030）
            counts = await self._registration_lifecycle_port.get_session_registration_counts(
                session,
                clinic_id=auth_context.clinic_id,
                session_id=result_dto.item.id,
            )
            response_dto = ClinicSessionMutationResponseDto(
                item=result_dto.item,
                practitioner_overlap_warnings=result_dto.practitioner_overlap_warnings,
                linked_unconsulted_count=counts.pending_unconsulted_count,
            )

            # 4. 同交易寫入 SCHEDULE_SESSION_SUBSTITUTED 安全稽核（含前後主診快照、代診原因與連動筆數，對齊 TC-064）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.SCHEDULE_SESSION_SUBSTITUTED,
                    target_type="CLINIC_SESSION",
                    target_id=response_dto.item.id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                    metadata={
                        "reason": payload.reason.strip() if payload.reason else None,
                        "newPractitionerName": response_dto.item.practitioner_name_snapshot,
                        "linkedUnconsultedCount": counts.pending_unconsulted_count,
                    },
                ),
                existing_session=session,
            )

        # 5. 提交交易並回傳 200（含 practitionerOverlapWarnings 與 linkedUnconsultedCount）
        return response_dto
