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
from medhub_api.modules.auth.use_cases.commands.revoke_all_user_sessions_use_case import (
    RevokeAllUserSessionsUseCase,
)
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase
from medhub_api.modules.staff.dto.staff_management_dto import StaffDetailResponseDto
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService


class DeactivateStaffUseCase:
    """停用員工帳號（1:1 對齊 01_03 開發文件流程 2：E1/E2/E5＋清空綁卡＋0 秒撤銷全裝置 Session）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        lock_clinic_use_case: LockClinicUseCase,
        staff_command_service: StaffCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
        revoke_all_user_sessions_use_case: RevokeAllUserSessionsUseCase,
    ) -> None:
        self._uow = uow
        self._lock_clinic_use_case = lock_clinic_use_case
        self._staff_command_service = staff_command_service
        self._write_audit_log_use_case = write_audit_log_use_case
        self._revoke_all_user_sessions_use_case = revoke_all_user_sessions_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        user_id: UUID,
    ) -> StaffDetailResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            # 1. 交易首句執行 LockClinicUseCase（SELECT clinics FOR UPDATE）序列化保護 E1/E5
            clinic = await self._lock_clinic_use_case.execute(
                auth_context.clinic_id,
                existing_session=session,
            )

            # 2. 驗證防自鎖、E2、未停用、E1、E5 擴大防護並寫入 is_active=False（禁硬刪）＋物理清空綁卡
            result = await self._staff_command_service.deactivate_staff(
                session,
                clinic_id=auth_context.clinic_id,
                actor_user_id=auth_context.user_id,
                actor_permissions=auth_context.permissions,
                target_user_id=user_id,
                allow_password_login=clinic.allow_password_login,
            )

            # 3. 同一交易內寫入 STAFF_DEACTIVATED 稽核；若原已綁卡同步補記 STAFF_BADGE_UNBOUND
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.STAFF_DEACTIVATED,
                    target_type="USER",
                    target_id=result.staff.id,
                    target_is_clinic_owner=result.target_is_clinic_owner,
                    before_data={"isActive": True},
                    after_data={"isActive": False},
                ),
                existing_session=session,
            )

            for old_hint in result.unbound_badge_hints:
                await self._write_audit_log_use_case.execute(
                    WriteAuditLogCommand(
                        clinic_id=auth_context.clinic_id,
                        actor_user_id=auth_context.user_id,
                        actor_scope=AuditActorScope.CLINIC,
                        actor_name_snapshot=auth_context.display_name,
                        event_type=AuditEventType.STAFF_BADGE_UNBOUND,
                        target_type="USER",
                        target_id=result.staff.id,
                        target_is_clinic_owner=result.target_is_clinic_owner,
                        before_data={"badgeDisplayHint": old_hint},
                        after_data={"badgeDisplayHint": None},
                        metadata={"reason": "ACCOUNT_DEACTIVATED"},
                    ),
                    existing_session=session,
                )

        # 4. 交易提交後 0 秒批次撤銷該帳號所有裝置 Redis Session
        await self._revoke_all_user_sessions_use_case.execute(result.staff.id)
        return result.staff
