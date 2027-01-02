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
from medhub_api.modules.registration.dto.registration_dto import (
    RegistrationDetailResponseDto,
    RescheduleRegistrationRequestDto,
)
from medhub_api.modules.registration.services.commands.registration_command_service import (
    RegistrationCommandService,
)
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
)
from medhub_api.modules.schedule.use_cases.commands.lock_and_allocate_session_sequence_use_case import (
    LockAndAllocateSessionSequenceUseCase,
)


class RescheduleRegistrationUseCase:
    """併發原子跨診次改掛與停診改約流程（UUID 升冪雙鎖防死鎖＋失敗全回滾，對齊 02_03 API #7、流程 B、TC-039～042）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        lock_and_allocate_use_case: LockAndAllocateSessionSequenceUseCase,
        registration_command_service: RegistrationCommandService,
        registration_query_service: RegistrationQueryService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._lock_and_allocate_use_case = lock_and_allocate_use_case
        self._registration_command_service = registration_command_service
        self._registration_query_service = registration_query_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        registration_id: UUID,
        payload: RescheduleRegistrationRequestDto,
    ) -> RegistrationDetailResponseDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 開啟單一 UnitOfWork 交易（任一步驗證失敗立即全交易回滾，確保原單狀態與號序 100% 完好，TC-041）
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            # 2a. 預讀原掛號來源診次並阻擋改掛至原同一診次（400 REGISTRATION_SAME_SESSION_RESCHEDULE）
            source_session_id = (
                await self._registration_command_service.get_source_session_id_for_reschedule(
                    session,
                    clinic_id=auth_context.clinic_id,
                    registration_id=registration_id,
                    target_session_id=payload.target_session_id,
                )
            )

            # 2b. [UseCase] 以固定 UUID 升冪順序（ORDER BY id ASC FOR UPDATE）一次鎖定雙診次防死鎖（D-07）
            locked_sessions = await self._lock_and_allocate_use_case.lock_sessions_ordered(
                session,
                clinic_id=auth_context.clinic_id,
                session_ids=[source_session_id, payload.target_session_id],
            )
            source_session = locked_sessions[source_session_id]
            target_session = locked_sessions[payload.target_session_id]

            # 2c. 鎖定掛號並完成狀態機、RescheduleTargetPolicy、非過去日期、類型／約時覆寫、防重掛與名額全檢核
            plan = await self._registration_command_service.prepare_reschedule(
                session,
                clinic_id=auth_context.clinic_id,
                registration_id=registration_id,
                source_session=source_session,
                target_session=target_session,
                payload=payload,
            )

            # 2d. [UseCase] 驗證全過後於 UseCase 層原子遞增目標診次 next_sequence_no += 1（原診次號序永不回填，TC-042）
            new_sequence_no = await self._lock_and_allocate_use_case.allocate_next_sequence(
                session,
                clinic_id=auth_context.clinic_id,
                session_id=target_session.id,
            )

            # 2e. 原地更新同筆 registrations 並寫入 registration_reschedule_logs 留痕（TC-039、TC-040）
            before_data, after_data = await self._registration_command_service.apply_reschedule(
                session,
                clinic_id=auth_context.clinic_id,
                plan=plan,
                new_sequence_no=new_sequence_no,
                actor_user_id=auth_context.user_id,
                actor_name_snapshot=auth_context.display_name,
            )

            # 2f. 同交易寫入 REGISTRATION_RESCHEDULED 安全稽核（零臨床明文，對齊 02_03/D-10）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.REGISTRATION_RESCHEDULED,
                    target_type="REGISTRATION",
                    target_id=registration_id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                    metadata={
                        "fromSessionId": str(plan.from_session_id),
                        "fromSequenceNo": plan.from_sequence_no,
                        "toSessionId": str(plan.to_session_id),
                        "toSequenceNo": new_sequence_no,
                        "isOverbooked": plan.is_overbooked,
                        "reason": plan.reason,
                    },
                ),
                existing_session=session,
            )

            # 3. 載入最新掛號詳情與改掛軌跡回傳 200 RegistrationDetailResponseDto
            return await self._registration_query_service.get_registration_detail(
                clinic_id=auth_context.clinic_id,
                registration_id=registration_id,
                auth_context=auth_context,
                session=session,
            )
