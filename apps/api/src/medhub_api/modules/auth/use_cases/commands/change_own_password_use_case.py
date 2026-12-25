from dataclasses import dataclass

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.password_hasher import MIN_PASSWORD_LENGTH, PasswordHasher
from medhub_api.common.security.permissions import PermissionResolver
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.dto.auth_dto import AuthLoginResultDto
from medhub_api.modules.auth.enums.auth_method import AuthMethod
from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService
from medhub_api.modules.auth.use_cases.commands.revoke_all_user_sessions_use_case import (
    RevokeAllUserSessionsUseCase,
)
from medhub_api.modules.auth.use_cases.queries.get_current_user_profile_query_use_case import (
    GetCurrentUserProfileQueryUseCase,
)
from medhub_api.modules.staff.dto.staff_dto import UpdateUserPasswordCommand
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService
from medhub_api.modules.staff.use_cases.commands.update_user_password_use_case import (
    UpdateUserPasswordUseCase,
)


@dataclass(frozen=True, slots=True)
class ChangeOwnPasswordCommand:
    auth_context: AuthContext
    current_password: str
    new_password: str


class ChangeOwnPasswordUseCase:
    """自行／首次強制改密流程（1:1 對齊 01_02 開發文件流程 3，含 Session Fixation 輪換防禦）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        staff_query_service: StaffQueryService,
        password_hasher: PasswordHasher,
        update_user_password_use_case: UpdateUserPasswordUseCase,
        write_audit_log_use_case: WriteAuditLogUseCase,
        revoke_all_user_sessions_use_case: RevokeAllUserSessionsUseCase,
        session_command_service: SessionCommandService,
        get_current_user_profile_use_case: GetCurrentUserProfileQueryUseCase,
    ) -> None:
        self._uow = uow
        self._staff_query_service = staff_query_service
        self._password_hasher = password_hasher
        self._update_user_password_use_case = update_user_password_use_case
        self._write_audit_log_use_case = write_audit_log_use_case
        self._revoke_all_user_sessions_use_case = revoke_all_user_sessions_use_case
        self._session_command_service = session_command_service
        self._get_current_user_profile_use_case = get_current_user_profile_use_case

    async def execute(self, command: ChangeOwnPasswordCommand) -> AuthLoginResultDto:
        auth_ctx = command.auth_context

        # 1. 驗證 new_password 長度 >= 8（不強迫大小寫與特殊符號，對齊 PRD §4.3 #4）
        if len(command.new_password) < MIN_PASSWORD_LENGTH:
            raise BusinessException(
                code=ErrorCode.PASSWORD_TOO_SHORT,
                message_key="errors.auth.passwordTooShort",
                status_code=400,
            )

        # 2. 查詢目前登入者帳號快照，驗證 password_hash 非空（E9 僅卡建檔未設密者阻擋）
        user_snapshot = await self._staff_query_service.find_auth_snapshot_by_id(auth_ctx.user_id)
        if user_snapshot is None or not user_snapshot.is_active:
            raise BusinessException(
                code=ErrorCode.SESSION_REVOKED,
                message_key="errors.auth.sessionRevoked",
                status_code=401,
            )
        if not user_snapshot.password_hash:
            raise BusinessException(
                code=ErrorCode.PASSWORD_NOT_SET,
                message_key="errors.auth.passwordNotSet",
                status_code=400,
            )

        # 3. 驗證 current_password 與現有 password_hash 相符
        matched = await self._password_hasher.verify_password(
            command.current_password,
            user_snapshot.password_hash,
        )
        if not matched:
            raise BusinessException(
                code=ErrorCode.CURRENT_PASSWORD_INCORRECT,
                message_key="errors.auth.currentPasswordIncorrect",
                status_code=400,
            )

        # 4. 若為首次／重設強制改密（must_change_password==True），新密碼不可與臨時密碼相同
        was_forced_first_login = user_snapshot.must_change_password
        if was_forced_first_login and command.new_password == command.current_password:
            raise BusinessException(
                code=ErrorCode.PASSWORD_SAME_AS_TEMPORARY,
                message_key="errors.auth.passwordSameAsTemporary",
                status_code=400,
            )

        # 5. 於 thread pool 產生新密碼 Argon2id 雜湊
        new_password_hash = await self._password_hasher.hash_password(command.new_password)

        # 6. 開啟單一 UnitOfWork 交易：同交易更新密碼並寫入 PASSWORD_CHANGED 稽核（對齊 D-27）
        actor_scope = (
            AuditActorScope.PLATFORM
            if user_snapshot.account_scope == AccountScope.PLATFORM
            else AuditActorScope.CLINIC
        )
        is_owner = ClinicRole.CLINIC_OWNER in user_snapshot.roles
        async with self._uow.transaction(clinic_id=user_snapshot.clinic_id) as session:
            updated_snapshot = await self._update_user_password_use_case.execute(
                UpdateUserPasswordCommand(
                    user_id=user_snapshot.id,
                    password_hash=new_password_hash,
                ),
                existing_session=session,
            )
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=user_snapshot.clinic_id,
                    actor_user_id=user_snapshot.id,
                    actor_scope=actor_scope,
                    actor_name_snapshot=user_snapshot.display_name,
                    event_type=AuditEventType.PASSWORD_CHANGED,
                    target_type="USER",
                    target_id=user_snapshot.id,
                    target_is_clinic_owner=is_owner,
                    after_data={"mustChangePassword": False},
                    metadata={"wasForcedFirstLogin": was_forced_first_login},
                ),
                existing_session=session,
            )

        # 7. 交易提交後執行 Session 輪換（撤銷所有舊裝置 Session 並立刻為目前裝置頒發全新 session_id，對齊 D-13）
        await self._revoke_all_user_sessions_use_case.execute(updated_snapshot.id)
        try:
            auth_method = AuthMethod(auth_ctx.auth_method)
        except ValueError:
            auth_method = AuthMethod.PASSWORD
        new_session = await self._session_command_service.create_session(
            user_id=updated_snapshot.id,
            account_scope=updated_snapshot.account_scope,
            clinic_id=updated_snapshot.clinic_id,
            auth_method=auth_method,
            used_rescue_channel=auth_ctx.used_rescue_channel,
        )

        # 8. 回傳更新後之 CurrentUserResponseDto 與新 session_id 供 Controller 更新 Cookie
        refreshed_context = AuthContext(
            user_id=updated_snapshot.id,
            account_scope=updated_snapshot.account_scope,
            clinic_id=updated_snapshot.clinic_id,
            email=updated_snapshot.email,
            display_name=updated_snapshot.display_name,
            roles=updated_snapshot.roles,
            permissions=PermissionResolver.resolve(
                updated_snapshot.account_scope,
                updated_snapshot.roles,
                updated_snapshot.permission_overrides,
            ),
            must_change_password=updated_snapshot.must_change_password,
            preferred_locale=updated_snapshot.preferred_locale,
            session_id=new_session.session_id,
            auth_method=auth_method.value,
            used_rescue_channel=auth_ctx.used_rescue_channel,
        )
        profile = await self._get_current_user_profile_use_case.execute(refreshed_context)
        return AuthLoginResultDto(user=profile, session_id=new_session.session_id)
