from dataclasses import dataclass

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.common.security.permissions import PermissionResolver
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.dto.auth_dto import AuthLoginResultDto, CreateSessionCommand
from medhub_api.modules.auth.enums.auth_method import AuthMethod
from medhub_api.modules.auth.use_cases.commands.create_session_use_case import CreateSessionUseCase
from medhub_api.modules.auth.use_cases.queries.get_current_user_profile_query_use_case import (
    GetCurrentUserProfileQueryUseCase,
)
from medhub_api.modules.staff.services.queries.staff_query_service import (
    StaffQueryService,
    normalize_email,
)


@dataclass(frozen=True, slots=True)
class PlatformLoginCommand:
    email: str
    password: str
    ip_address: str | None = None
    user_agent: str | None = None


class PlatformLoginUseCase:
    """平台管理員獨立登入流程（不受診所登入政策開關影響，嚴格僅查 PLATFORM 帳號，對齊 D-09）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        staff_query_service: StaffQueryService,
        password_hasher: PasswordHasher,
        create_session_use_case: CreateSessionUseCase,
        write_audit_log_use_case: WriteAuditLogUseCase,
        get_current_user_profile_use_case: GetCurrentUserProfileQueryUseCase,
    ) -> None:
        self._uow = uow
        self._staff_query_service = staff_query_service
        self._password_hasher = password_hasher
        self._create_session_use_case = create_session_use_case
        self._write_audit_log_use_case = write_audit_log_use_case
        self._get_current_user_profile_use_case = get_current_user_profile_use_case

    async def execute(self, command: PlatformLoginCommand) -> AuthLoginResultDto:
        normalized_email = normalize_email(command.email)

        # 1. 以小寫正規化 Email 嚴格僅查詢 account_scope=PLATFORM 之帳號（診所帳號一律不查）
        user = await self._staff_query_service.find_platform_user_by_email(
            raw_email=normalized_email
        )

        # 2. 驗證帳號存在、啟用且 Argon2id 密碼相符（不符統一回 401 並記失敗稽核，絕不記明文密碼）
        failure_reason: str | None = None
        if user is None:
            failure_reason = "PLATFORM_ACCOUNT_NOT_FOUND"
        elif not user.is_active:
            failure_reason = "PLATFORM_ACCOUNT_INACTIVE"
        elif not user.password_hash:
            failure_reason = "PASSWORD_NOT_SET"
        elif not await self._password_hasher.verify_password(command.password, user.password_hash):
            failure_reason = "PASSWORD_MISMATCH"

        if failure_reason is not None or user is None:
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=None,
                    actor_user_id=user.id if user is not None else None,
                    actor_scope=AuditActorScope.PLATFORM
                    if user is not None
                    else AuditActorScope.ANONYMOUS,
                    actor_name_snapshot=user.display_name if user is not None else normalized_email,
                    event_type=AuditEventType.LOGIN_FAILED,
                    target_type="USER" if user is not None else None,
                    target_id=user.id if user is not None else None,
                    metadata={
                        "authMethod": AuthMethod.PASSWORD.value,
                        "email": normalized_email,
                        "failureReason": failure_reason or "PLATFORM_ACCOUNT_NOT_FOUND",
                        "ipAddress": command.ip_address,
                        "userAgent": command.user_agent,
                    },
                )
            )
            raise BusinessException(
                code=ErrorCode.INVALID_CREDENTIALS,
                message_key="errors.auth.invalidCredentials",
                status_code=401,
            )

        # 3. 跨 Boundary 呼叫 CreateSessionUseCase 建立 PLATFORM 專屬 Redis Session
        session_record = await self._create_session_use_case.execute(
            CreateSessionCommand(
                user_id=user.id,
                account_scope=AccountScope.PLATFORM,
                clinic_id=None,
                auth_method=AuthMethod.PASSWORD,
                used_rescue_channel=False,
            )
        )

        # 4. 寫入 LOGIN_SUCCEEDED 稽核（actorScope=PLATFORM）
        async with self._uow.transaction() as session:
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=None,
                    actor_user_id=user.id,
                    actor_scope=AuditActorScope.PLATFORM,
                    actor_name_snapshot=user.display_name,
                    event_type=AuditEventType.LOGIN_SUCCEEDED,
                    target_type="USER",
                    target_id=user.id,
                    metadata={
                        "authMethod": AuthMethod.PASSWORD.value,
                        "ipAddress": command.ip_address,
                        "userAgent": command.user_agent,
                    },
                ),
                existing_session=session,
            )

        # 5. 組裝 CurrentUserResponseDto 與新 session_id 供 Controller 寫入 Cookie
        auth_context = AuthContext(
            user_id=user.id,
            account_scope=AccountScope.PLATFORM,
            clinic_id=None,
            email=user.email,
            display_name=user.display_name,
            roles=frozenset(),
            permissions=PermissionResolver.resolve(AccountScope.PLATFORM, frozenset()),
            must_change_password=user.must_change_password,
            preferred_locale=user.preferred_locale,
            session_id=session_record.session_id,
            auth_method=AuthMethod.PASSWORD.value,
            used_rescue_channel=False,
        )
        profile = await self._get_current_user_profile_use_case.execute(auth_context)
        return AuthLoginResultDto(user=profile, session_id=session_record.session_id)
