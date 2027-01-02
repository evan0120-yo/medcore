from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    NoOpSessionRegistrationLifecyclePort,
    SessionRegistrationLifecyclePort,
)
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)


class FinalizeSuspendingSessionUseCase:
    """停診收尾自動歸零收口 UseCase（SUSPENDING → SUSPENDED，對齊 02_03/D-03）。

    職責：
    - 供 `02_04`／PRD `03` 結案流或 `registration` 模組在看診中病患離診後同交易（或獨立交易）觸發。
    - 鎖定目標診次並確認狀態為 `SUSPENDING` 且 `IN_CONSULTATION == 0` 後，自動將診次推進至
      `SUSPENDED`（同步釋放 PG16 Partial `EXCLUDE USING gist` 實體診間排他鎖）並留存稽核。
    """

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
        *,
        clinic_id: UUID,
        session_id: UUID,
        actor_user_id: UUID | None = None,
        actor_name_snapshot: str = "系統自動收口",
        existing_session: AsyncSession | None = None,
    ) -> bool:
        if existing_session is not None:
            return await self._execute_in_session(
                existing_session,
                clinic_id=clinic_id,
                session_id=session_id,
                actor_user_id=actor_user_id,
                actor_name_snapshot=actor_name_snapshot,
            )
        async with self._uow.transaction(clinic_id=clinic_id) as session:
            return await self._execute_in_session(
                session,
                clinic_id=clinic_id,
                session_id=session_id,
                actor_user_id=actor_user_id,
                actor_name_snapshot=actor_name_snapshot,
            )

    async def _execute_in_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        actor_user_id: UUID | None,
        actor_name_snapshot: str,
    ) -> bool:
        # 1. FOR UPDATE 鎖定診次，若非 SUSPENDING 直接冪等返回 False
        before_data = await self._schedule_command_service.lock_suspending_session_before_data(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
        )
        if before_data is None:
            return False

        # 2. 透過 Port 同交易檢查該診次目前 IN_CONSULTATION 筆數；若仍 > 0 維持 SUSPENDING 返回 False
        counts = await self._registration_lifecycle_port.get_session_registration_counts(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
        )
        if counts.in_consultation_count > 0:
            return False

        # 3. IN_CONSULTATION == 0：將診次正式推進為 SUSPENDED（自動釋放 PG16 Partial EXCLUDE 診間排他鎖）
        (
            finalized_dto,
            after_data,
        ) = await self._schedule_command_service.finalize_suspending_session(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
        )

        # 4. 同交易寫入 SCHEDULE_SESSION_SUSPENDED 稽核（標記由 SUSPENDING 歸零自動收口）
        await self._write_audit_log_use_case.execute(
            WriteAuditLogCommand(
                clinic_id=clinic_id,
                actor_user_id=actor_user_id,
                actor_scope=AuditActorScope.CLINIC
                if actor_user_id is not None
                else AuditActorScope.ANONYMOUS,
                actor_name_snapshot=actor_name_snapshot,
                event_type=AuditEventType.SCHEDULE_SESSION_SUSPENDED,
                target_type="CLINIC_SESSION",
                target_id=finalized_dto.id,
                target_is_clinic_owner=False,
                before_data=before_data,
                after_data=after_data,
                metadata={
                    "finalizedFromSuspending": True,
                    "resultingStatus": finalized_dto.status.value,
                    "suspendReason": finalized_dto.suspend_reason,
                },
            ),
            existing_session=session,
        )
        return True
