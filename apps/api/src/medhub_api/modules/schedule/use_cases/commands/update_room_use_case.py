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
from medhub_api.modules.schedule.dto.schedule_dto import ClinicRoomDto, UpdateRoomRequestDto
from medhub_api.modules.schedule.services.commands.schedule_command_service import (
    ScheduleCommandService,
)


class UpdateRoomUseCase:
    """編輯或軟停用／重新啟用診間流程（嚴禁物理刪除、絕不修改歷史診次快照，對齊 02_02 API #03）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        schedule_command_service: ScheduleCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._schedule_command_service = schedule_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        room_id: UUID,
        payload: UpdateRoomRequestDto,
    ) -> ClinicRoomDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 開啟單一 UnitOfWork 交易：鎖定查核診間並更新（絕不動歷史診次快照）
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            room_dto, before_data, after_data = await self._schedule_command_service.update_room(
                session,
                clinic_id=auth_context.clinic_id,
                room_id=room_id,
                payload=payload,
            )

            # 3. 同交易寫入 SCHEDULE_ROOM_UPDATED 安全稽核（含前後值與啟用切換）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.SCHEDULE_ROOM_UPDATED,
                    target_type="CLINIC_ROOM",
                    target_id=room_dto.id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                    metadata={"roomName": room_dto.name, "isActive": room_dto.is_active},
                ),
                existing_session=session,
            )

        # 4. 提交交易並回傳 200 ClinicRoomDto
        return room_dto
