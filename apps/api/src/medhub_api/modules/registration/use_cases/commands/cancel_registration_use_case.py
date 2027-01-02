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
    CancelRegistrationRequestDto,
    RegistrationItemDto,
)
from medhub_api.modules.registration.services.commands.registration_command_service import (
    RegistrationCommandService,
)
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
)


class CancelRegistrationUseCase:
    """看診前留痕退掛流程（禁硬刪、號序永不回填，對齊 02_03 API #8、流程 C、TC-036、TC-040、TC-042）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        registration_command_service: RegistrationCommandService,
        registration_query_service: RegistrationQueryService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._registration_command_service = registration_command_service
        self._registration_query_service = registration_query_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        registration_id: UUID,
        payload: CancelRegistrationRequestDto,
    ) -> RegistrationItemDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 開啟單一 UnitOfWork 交易：鎖定驗證看診前狀態、標記 CANCELLED 留痕與寫稽核
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            # 2a. 鎖定並標記 CANCELLED（看診中與終態分別拋 409）
            (
                cancelled_id,
                before_data,
                after_data,
            ) = await self._registration_command_service.cancel_registration(
                session,
                clinic_id=auth_context.clinic_id,
                registration_id=registration_id,
                payload=payload,
                actor_user_id=auth_context.user_id,
                actor_name_snapshot=auth_context.display_name,
            )

            # 2b. 同交易寫入 REGISTRATION_CANCELLED 安全稽核（零臨床明文，對齊 02_03/D-10）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.REGISTRATION_CANCELLED,
                    target_type="REGISTRATION",
                    target_id=cancelled_id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                    metadata={
                        "previousStatus": before_data["status"],
                        "sessionId": before_data["sessionId"],
                        "sequenceNo": before_data["sequenceNo"],
                        "cancelReason": after_data["cancelReason"],
                    },
                ),
                existing_session=session,
            )

            # 3. 組裝並回傳 200 RegistrationItemDto
            return await self._registration_query_service.get_registration_item_by_id(
                clinic_id=auth_context.clinic_id,
                registration_id=cancelled_id,
                session=session,
            )
