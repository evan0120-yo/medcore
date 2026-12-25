from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import PermissionResolver
from medhub_api.modules.auth.services.commands.session_command_service import SessionCommandService
from medhub_api.modules.auth.services.queries.session_query_service import SessionQueryService
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class VerifySessionQueryUseCase:
    """認證守門核心：讀 Redis Session 並即時核對 PG 最新帳號快照與角色權限（對齊流程 6、D-12）。"""

    def __init__(
        self,
        session_query_service: SessionQueryService,
        session_command_service: SessionCommandService,
        staff_query_service: StaffQueryService,
    ) -> None:
        self._session_query_service = session_query_service
        self._session_command_service = session_command_service
        self._staff_query_service = staff_query_service

    async def execute(self, session_id: str | None) -> AuthContext:
        # 1. 檢查 Cookie 是否攜帶 session_id（無 Cookie 回 401 UNAUTHORIZED）
        if not session_id:
            raise BusinessException(
                code=ErrorCode.UNAUTHORIZED,
                message_key="errors.auth.unauthorized",
                status_code=401,
            )

        # 2. 查詢 Redis Session（不存在或已撤銷回 401 SESSION_REVOKED）
        session_record = await self._session_query_service.find_session(session_id)
        if session_record is None:
            raise BusinessException(
                code=ErrorCode.SESSION_REVOKED,
                message_key="errors.auth.sessionRevoked",
                status_code=401,
            )

        # 3. 即時查詢資料庫最新帳號狀態與角色（方案 A，確保停用與改權 0 秒生效）
        user_snapshot = await self._staff_query_service.find_auth_snapshot_by_id(
            session_record.user_id
        )
        if user_snapshot is None or not user_snapshot.is_active:
            await self._session_command_service.delete_session(
                session_id=session_id,
                user_id=session_record.user_id,
            )
            raise BusinessException(
                code=ErrorCode.SESSION_REVOKED,
                message_key="errors.auth.sessionRevoked",
                status_code=401,
            )

        # 4. 依最新角色聯集＋個人 GRANT/DENY 覆寫解析語意化權限並回傳強型別 AuthContext（0 秒生效）
        permissions = PermissionResolver.resolve(
            user_snapshot.account_scope,
            user_snapshot.roles,
            user_snapshot.permission_overrides,
        )
        return AuthContext(
            user_id=user_snapshot.id,
            account_scope=user_snapshot.account_scope,
            clinic_id=user_snapshot.clinic_id,
            email=user_snapshot.email,
            display_name=user_snapshot.display_name,
            roles=user_snapshot.roles,
            permissions=permissions,
            must_change_password=user_snapshot.must_change_password,
            preferred_locale=user_snapshot.preferred_locale,
            session_id=session_id,
            auth_method=session_record.auth_method.value,
            used_rescue_channel=session_record.used_rescue_channel,
        )
