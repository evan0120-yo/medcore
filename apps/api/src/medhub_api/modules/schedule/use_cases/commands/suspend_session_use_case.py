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
    SuspendSessionRequestDto,
    SuspendSessionResponseDto,
)
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    NoOpSessionRegistrationLifecyclePort,
    SessionRegistrationLifecyclePort,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)
from medhub_api.modules.schedule.services.policies.session_suspend_policy import (
    GracefulDrainSuspendPolicy,
    SessionSuspendPolicy,
)


class SuspendSessionUseCase:
    """診次停診與優雅停診收尾流程（對齊 02_02 API #18、02_03 API #2、D-03、D-04、TC-031）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        schedule_command_service: ScheduleCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
        registration_lifecycle_port: SessionRegistrationLifecyclePort | None = None,
        session_suspend_policy: SessionSuspendPolicy | None = None,
    ) -> None:
        self._uow = uow
        self._schedule_command_service = schedule_command_service
        self._write_audit_log_use_case = write_audit_log_use_case
        self._registration_lifecycle_port: SessionRegistrationLifecyclePort = (
            registration_lifecycle_port or NoOpSessionRegistrationLifecyclePort()
        )
        self._session_suspend_policy: SessionSuspendPolicy = (
            session_suspend_policy or GracefulDrainSuspendPolicy()
        )

    async def execute(
        self,
        auth_context: AuthContext,
        session_id: UUID,
        payload: SuspendSessionRequestDto,
    ) -> SuspendSessionResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 開啟單一 UnitOfWork 交易：鎖定診次驗 OPEN、透過 Port 統計掛號、經策略判狀態並批次轉待改約
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            # 2a. FOR UPDATE 鎖定診次並驗證必為 OPEN（SUSPENDING/SUSPENDED/CLOSED 回對應 409）
            before_data = await self._schedule_command_service.assert_session_open_for_suspend(
                session,
                clinic_id=auth_context.clinic_id,
                session_id=session_id,
            )

            # 2b. 透過 Port 同交易統計該診次 IN_CONSULTATION / 未進診間 / COMPLETED 筆數
            counts = await self._registration_lifecycle_port.get_session_registration_counts(
                session,
                clinic_id=auth_context.clinic_id,
                session_id=session_id,
            )

            # 2c. 交由 SessionSuspendPolicy 決定目標狀態（有看診中且未確認拋 409；已確認轉 SUSPENDING；否則轉 SUSPENDED）
            decision = self._session_suspend_policy.decide(
                counts=counts,
                confirm_with_active_consultation=payload.confirm_with_active_consultation,
            )

            # 2d. 寫入診次新狀態（SUSPENDING 續保實體診間 PG 排他鎖；SUSPENDED 自動釋放鎖）與停診原因
            session_dto, after_data = await self._schedule_command_service.apply_session_suspension(
                session,
                clinic_id=auth_context.clinic_id,
                session_id=session_id,
                target_status=decision.target_status,
                reason=payload.reason,
            )

            # 2e. 透過 Port 同交易委由 registration 執行 SessionSuspensionDispositionPolicy（未進診間者批次轉待改約 TC-031）
            disposition = (
                await self._registration_lifecycle_port.apply_session_suspension_disposition(
                    session,
                    clinic_id=auth_context.clinic_id,
                    session_id=session_id,
                )
            )

            # 2f. 同交易寫入 SCHEDULE_SESSION_SUSPENDED 安全稽核（含目標狀態、影響筆數、看診中筆數與停診原因，對齊 TC-064）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.SCHEDULE_SESSION_SUSPENDED,
                    target_type="CLINIC_SESSION",
                    target_id=session_dto.id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                    metadata={
                        "resultingStatus": session_dto.status.value,
                        "affectedRegistrationCount": disposition.affected_registration_count,
                        "inConsultationCount": counts.in_consultation_count,
                        "suspendReason": session_dto.suspend_reason,
                    },
                ),
                existing_session=session,
            )

        # 3. 提交交易並回傳 200 SuspendSessionResponseDto
        return SuspendSessionResponseDto(
            item=session_dto,
            affected_registration_count=disposition.affected_registration_count,
            in_consultation_count=counts.in_consultation_count,
        )
