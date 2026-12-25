from uuid import UUID

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.credential_hasher import CredentialHasher
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.staff.dto.staff_management_dto import (
    BindStaffBadgeRequestDto,
    StaffDetailResponseDto,
)
from medhub_api.modules.staff.services.commands.staff_command_service import (
    StaffCommandService,
    validate_badge_code,
)


class BindOrReplaceStaffBadgeUseCase:
    """綁定或換綁員工卡（1:1 對齊流程 4：單一交易原子覆蓋，滿足 E5 換綁不斷鏈與 E7/E8）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        staff_command_service: StaffCommandService,
        credential_hasher: CredentialHasher,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._staff_command_service = staff_command_service
        self._credential_hasher = credential_hasher
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        user_id: UUID,
        payload: BindStaffBadgeRequestDto,
    ) -> StaffDetailResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 標準化卡號（trim、>= 4 碼）並計算 HMAC-SHA256 與 display_hint（****末4碼）
        normalized_badge = validate_badge_code(payload.badge_code)
        badge_hash = self._credential_hasher.hash_code(normalized_badge)
        display_hint = self._credential_hasher.build_display_hint(normalized_badge)

        # 2. 開啟單一交易驗證 E2、有效狀態、E8 重複卡號並原子覆蓋 user_credentials（刪舊插新不斷鏈）
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            result = await self._staff_command_service.bind_or_replace_badge(
                session,
                clinic_id=auth_context.clinic_id,
                actor_permissions=auth_context.permissions,
                target_user_id=user_id,
                badge_hash=badge_hash,
                badge_display_hint=display_hint,
            )

            # 3. 同交易寫入 STAFF_BADGE_BOUND 或 STAFF_BADGE_REPLACED 稽核（僅記 displayHint，禁記明文）
            event_type = (
                AuditEventType.STAFF_BADGE_REPLACED
                if result.was_replaced
                else AuditEventType.STAFF_BADGE_BOUND
            )
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=event_type,
                    target_type="USER",
                    target_id=result.staff.id,
                    target_is_clinic_owner=result.target_is_clinic_owner,
                    before_data=(
                        {"badgeDisplayHint": result.old_display_hint}
                        if result.was_replaced
                        else None
                    ),
                    after_data={"badgeDisplayHint": result.new_display_hint},
                ),
                existing_session=session,
            )

        # 4. 提交交易並回傳最新詳情
        return result.staff
