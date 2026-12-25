from dataclasses import dataclass

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.credential_hasher import CredentialHasher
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
from medhub_api.modules.staff.enums.credential_type import CredentialType
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


@dataclass(frozen=True, slots=True)
class LoginWithBadgeCommand:
    badge_code: str
    ip_address: str | None = None
    user_agent: str | None = None


class LoginWithBadgeUseCase:
    """診所員工卡純刷卡登入流程（1:1 對齊 01_02 開發文件流程 2，絕不落庫原卡號）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_query_service: ClinicQueryService,
        staff_query_service: StaffQueryService,
        credential_hasher: CredentialHasher,
        session_command_service: SessionCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
        get_current_user_profile_use_case: GetCurrentUserProfileQueryUseCase,
    ) -> None:
        self._uow = uow
        self._clinic_query_service = clinic_query_service
        self._staff_query_service = staff_query_service
        self._credential_hasher = credential_hasher
        self._session_command_service = session_command_service
        self._write_audit_log_use_case = write_audit_log_use_case
        self._get_current_user_profile_use_case = get_current_user_profile_use_case

    async def execute(self, command: LoginWithBadgeCommand) -> AuthLoginResultDto:
        # 1. 取得診所主檔並檢查 allow_badge_login == True
        clinic = await self._clinic_query_service.get_default_clinic()
        display_hint = self._credential_hasher.build_display_hint(command.badge_code)

        if not clinic.allow_badge_login:
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=clinic.id,
                    actor_user_id=None,
                    actor_scope=AuditActorScope.ANONYMOUS,
                    actor_name_snapshot=display_hint,
                    event_type=AuditEventType.LOGIN_FAILED,
                    metadata={
                        "authMethod": AuthMethod.STAFF_BADGE.value,
                        "displayHint": display_hint,
                        "failureReason": "BADGE_LOGIN_DISABLED",
                        "ipAddress": command.ip_address,
                        "userAgent": command.user_agent,
                    },
                )
            )
            raise BusinessException(
                code=ErrorCode.BADGE_LOGIN_DISABLED,
                message_key="errors.auth.badgeLoginDisabled",
                status_code=403,
            )

        # 2. 標準化卡號（trim）計算 HMAC-SHA256 雜湊與末 4 碼 display_hint
        normalized_badge = self._credential_hasher.normalize(command.badge_code)
        badge_hash = self._credential_hasher.hash_code(normalized_badge) if normalized_badge else ""

        # 3. 呼叫獨立解耦之 StaffQueryService.verify_badge_credential 反查有效持卡人與角色
        verified = (
            await self._staff_query_service.verify_badge_credential(
                clinic_id=clinic.id,
                credential_hash=badge_hash,
                credential_type=CredentialType.STAFF_BADGE,
            )
            if badge_hash
            else None
        )
        if verified is None:
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=clinic.id,
                    actor_user_id=None,
                    actor_scope=AuditActorScope.ANONYMOUS,
                    actor_name_snapshot=display_hint,
                    event_type=AuditEventType.LOGIN_FAILED,
                    metadata={
                        "authMethod": AuthMethod.STAFF_BADGE.value,
                        "displayHint": display_hint,
                        "failureReason": "BADGE_NOT_FOUND_OR_INACTIVE",
                        "ipAddress": command.ip_address,
                        "userAgent": command.user_agent,
                    },
                )
            )
            raise BusinessException(
                code=ErrorCode.INVALID_BADGE_CREDENTIAL,
                message_key="errors.auth.invalidBadgeCredential",
                status_code=401,
            )

        user = verified.user

        # 4. 建立全新 Redis Session 並註冊至 user_sessions 集合
        session_record = await self._session_command_service.create_session(
            user_id=user.id,
            account_scope=AccountScope.CLINIC,
            clinic_id=clinic.id,
            auth_method=AuthMethod.STAFF_BADGE,
            used_rescue_channel=False,
        )

        # 5. 開啟 UnitOfWork 交易寫入 LOGIN_SUCCEEDED 稽核（僅記 displayHint，絕不記原卡號）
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
                        "authMethod": AuthMethod.STAFF_BADGE.value,
                        "displayHint": verified.display_hint,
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
            auth_method=AuthMethod.STAFF_BADGE.value,
            used_rescue_channel=False,
        )
        profile = await self._get_current_user_profile_use_case.execute(auth_context)
        return AuthLoginResultDto(user=profile, session_id=session_record.session_id)
