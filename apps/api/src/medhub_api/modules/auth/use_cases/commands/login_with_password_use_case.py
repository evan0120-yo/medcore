from dataclasses import dataclass
from datetime import UTC, datetime

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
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
from medhub_api.modules.auth.dto.auth_dto import AuthLoginResultDto
from medhub_api.modules.auth.enums.auth_method import AuthMethod
from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService
from medhub_api.modules.auth.use_cases.queries.get_current_user_profile_query_use_case import (
    GetCurrentUserProfileQueryUseCase,
)
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.staff.dto.staff_dto import StaffAuthSnapshotDto
from medhub_api.modules.staff.services.queries.staff_query_service import (
    StaffQueryService,
    normalize_email,
)


@dataclass(frozen=True, slots=True)
class LoginWithPasswordCommand:
    email: str
    password: str
    ip_address: str | None = None
    user_agent: str | None = None


def _is_within_rescue_window(user: StaffAuthSnapshotDto, now: datetime) -> bool:
    if not user.is_active or ClinicRole.CLINIC_OWNER not in user.roles:
        return False
    expires_at = user.password_rescue_expires_at
    if expires_at is None:
        return False
    aware_expires = expires_at if expires_at.tzinfo is not None else expires_at.replace(tzinfo=UTC)
    return aware_expires > now


class LoginWithPasswordUseCase:
    """診所帳密登入流程（1:1 對齊 01_02 開發文件流程 1，含 E6 救援通道與 E9/E11 防呆）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_query_service: ClinicQueryService,
        staff_query_service: StaffQueryService,
        password_hasher: PasswordHasher,
        session_command_service: SessionCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
        get_current_user_profile_use_case: GetCurrentUserProfileQueryUseCase,
    ) -> None:
        self._uow = uow
        self._clinic_query_service = clinic_query_service
        self._staff_query_service = staff_query_service
        self._password_hasher = password_hasher
        self._session_command_service = session_command_service
        self._write_audit_log_use_case = write_audit_log_use_case
        self._get_current_user_profile_use_case = get_current_user_profile_use_case

    async def execute(self, command: LoginWithPasswordCommand) -> AuthLoginResultDto:
        normalized_email = normalize_email(command.email)

        # 1. 取得診所主檔（ClinicQueryService）與正規化 Email 對應之診所帳號（StaffQueryService）
        clinic = await self._clinic_query_service.get_default_clinic()
        user = await self._staff_query_service.find_clinic_user_by_email(
            clinic_id=clinic.id,
            raw_email=normalized_email,
        )

        # 2. 驗證帳號是否允許走帳密登入（關閉時僅放行 24h E6 救援窗內之有效 CLINIC_OWNER）
        used_rescue_channel = False
        if not clinic.allow_password_login:
            if user is not None and _is_within_rescue_window(user, datetime.now(UTC)):
                used_rescue_channel = True
            else:
                await self._record_login_failed(
                    clinic_id=clinic.id,
                    user=user,
                    normalized_email=normalized_email,
                    failure_reason="PASSWORD_LOGIN_DISABLED",
                    ip_address=command.ip_address,
                    user_agent=command.user_agent,
                )
                raise BusinessException(
                    code=ErrorCode.PASSWORD_LOGIN_DISABLED,
                    message_key="errors.auth.passwordLoginDisabled",
                    status_code=403,
                )

        # 3. 驗證帳號存在、is_active==True（E11）、password_hash 非空（E9）且 Argon2id 密碼相符
        failure_reason = await self._validate_credentials(user, command.password)
        if failure_reason is not None or user is None:
            await self._record_login_failed(
                clinic_id=clinic.id,
                user=user,
                normalized_email=normalized_email,
                failure_reason=failure_reason or "ACCOUNT_NOT_FOUND",
                ip_address=command.ip_address,
                user_agent=command.user_agent,
            )
            raise BusinessException(
                code=ErrorCode.INVALID_CREDENTIALS,
                message_key="errors.auth.invalidCredentials",
                status_code=401,
            )

        # 4. 建立全新 Redis Session 並註冊至 user_sessions 集合
        session_record = await self._session_command_service.create_session(
            user_id=user.id,
            account_scope=AccountScope.CLINIC,
            clinic_id=clinic.id,
            auth_method=AuthMethod.PASSWORD,
            used_rescue_channel=used_rescue_channel,
        )

        # 5. 開啟 UnitOfWork 交易寫入 LOGIN_SUCCEEDED 稽核（authMethod=PASSWORD, usedRescueChannel）
        is_owner = ClinicRole.CLINIC_OWNER in user.roles
        async with self._uow.transaction(clinic_id=clinic.id) as session:
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=clinic.id,
                    actor_user_id=user.id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=user.display_name,
                    event_type=AuditEventType.LOGIN_SUCCEEDED,
                    target_type="USER",
                    target_id=user.id,
                    target_is_clinic_owner=is_owner,
                    metadata={
                        "authMethod": AuthMethod.PASSWORD.value,
                        "usedRescueChannel": used_rescue_channel,
                        "ipAddress": command.ip_address,
                        "userAgent": command.user_agent,
                    },
                ),
                existing_session=session,
            )

        # 6. 組裝 CurrentUserResponseDto 與新 session_id 供 Controller 寫入 HttpOnly Cookie
        auth_context = AuthContext(
            user_id=user.id,
            account_scope=user.account_scope,
            clinic_id=user.clinic_id,
            email=user.email,
            display_name=user.display_name,
            roles=user.roles,
            permissions=PermissionResolver.resolve(
                user.account_scope,
                user.roles,
                user.permission_overrides,
            ),
            must_change_password=user.must_change_password,
            preferred_locale=user.preferred_locale,
            session_id=session_record.session_id,
            auth_method=AuthMethod.PASSWORD.value,
            used_rescue_channel=used_rescue_channel,
        )
        profile = await self._get_current_user_profile_use_case.execute(auth_context)
        return AuthLoginResultDto(user=profile, session_id=session_record.session_id)

    async def _validate_credentials(
        self,
        user: StaffAuthSnapshotDto | None,
        plain_password: str,
    ) -> str | None:
        if user is None:
            return "ACCOUNT_NOT_FOUND"
        if not user.is_active:
            return "ACCOUNT_INACTIVE"
        if not user.password_hash:
            return "PASSWORD_NOT_SET"
        matched = await self._password_hasher.verify_password(plain_password, user.password_hash)
        if not matched:
            return "PASSWORD_MISMATCH"
        return None

    async def _record_login_failed(
        self,
        *,
        clinic_id: object,
        user: StaffAuthSnapshotDto | None,
        normalized_email: str,
        failure_reason: str,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        from uuid import UUID

        resolved_clinic_id = clinic_id if isinstance(clinic_id, UUID) else None
        is_owner = user is not None and ClinicRole.CLINIC_OWNER in user.roles
        await self._write_audit_log_use_case.execute(
            WriteAuditLogCommand(
                clinic_id=resolved_clinic_id,
                actor_user_id=user.id if user is not None else None,
                actor_scope=AuditActorScope.CLINIC
                if user is not None
                else AuditActorScope.ANONYMOUS,
                actor_name_snapshot=user.display_name if user is not None else normalized_email,
                event_type=AuditEventType.LOGIN_FAILED,
                target_type="USER" if user is not None else None,
                target_id=user.id if user is not None else None,
                target_is_clinic_owner=is_owner,
                metadata={
                    "authMethod": AuthMethod.PASSWORD.value,
                    "email": normalized_email,
                    "failureReason": failure_reason,
                    "ipAddress": ip_address,
                    "userAgent": user_agent,
                },
            )
        )
