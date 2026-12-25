from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.credential_hasher import CredentialHasher
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.clinic.enums.clinic_field_enums import FieldSettingScope
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.staff.dto.staff_management_dto import (
    CreateStaffRequestDto,
    CreateStaffResponseDto,
)
from medhub_api.modules.staff.services.commands.staff_command_service import (
    StaffCommandService,
    normalize_staff_extension_fields,
    validate_badge_code,
)


class CreateStaffUseCase:
    """建立員工帳號（含動態欄位規則、選配現場刷卡同步綁卡與 Hybrid RBAC 覆寫，對齊 API #10）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_query_service: ClinicQueryService,
        staff_command_service: StaffCommandService,
        password_hasher: PasswordHasher,
        credential_hasher: CredentialHasher,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._clinic_query_service = clinic_query_service
        self._staff_command_service = staff_command_service
        self._password_hasher = password_hasher
        self._credential_hasher = credential_hasher
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        payload: CreateStaffRequestDto,
    ) -> CreateStaffResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 驗證 E2 權限、防提權與合法個人權限覆寫
        unique_roles, normalized_overrides = (
            self._staff_command_service.validate_create_authorization(
                actor_permissions=auth_context.permissions,
                roles=payload.roles,
                overrides=payload.permission_overrides,
            )
        )

        # 2. 標準化 6 項預置擴充欄位，並跨 Boundary 讀取診所登入政策與欄位規則檢核必填
        normalized_fields = normalize_staff_extension_fields(
            medical_license_number=payload.medical_license_number,
            controlled_drug_license_number=payload.controlled_drug_license_number,
            job_title=payload.job_title,
            employee_code=payload.employee_code,
            phone=payload.phone,
            notes=payload.notes,
        )
        clinic = await self._clinic_query_service.get_by_id(auth_context.clinic_id)
        if clinic is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        await self._clinic_query_service.validate_values_against_rules(
            auth_context.clinic_id,
            scope=FieldSettingScope.STAFF,
            values=normalized_fields.as_field_values_map(),
            roles=unique_roles,
        )

        # 3. 依診所 allow_password_login 決定是否核發 12 碼一次性臨時密碼（非阻塞 Argon2id）
        temporary_password: str | None = None
        password_hash: str | None = None
        must_change_password = False
        if clinic.allow_password_login:
            temporary_password = self._password_hasher.generate_temporary_password()
            password_hash = await self._password_hasher.hash_password(temporary_password)
            must_change_password = True

        # 4. 若提供選配現場員工卡，標準化並計算 HMAC-SHA256 與末 4 碼提示
        badge_hash: str | None = None
        badge_display_hint: str | None = None
        if payload.badge_code is not None and payload.badge_code.strip():
            normalized_badge = validate_badge_code(payload.badge_code)
            badge_hash = self._credential_hasher.hash_code(normalized_badge)
            badge_display_hint = self._credential_hasher.build_display_hint(normalized_badge)

        # 5. 開啟單一交易驗證 E10/E8 並寫入帳號、角色、覆寫、選配卡片與對應稽核
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            result = await self._staff_command_service.create_staff(
                session,
                clinic_id=auth_context.clinic_id,
                actor_permissions=auth_context.permissions,
                payload=payload,
                unique_roles=unique_roles,
                normalized_fields=normalized_fields,
                normalized_overrides=normalized_overrides,
                password_hash=password_hash,
                must_change_password=must_change_password,
                badge_hash=badge_hash,
                badge_display_hint=badge_display_hint,
            )

            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.STAFF_CREATED,
                    target_type="USER",
                    target_id=result.staff.id,
                    target_is_clinic_owner=result.is_clinic_owner,
                    after_data=result.after_data,
                ),
                existing_session=session,
            )

            if result.badge_display_hint is not None:
                await self._write_audit_log_use_case.execute(
                    WriteAuditLogCommand(
                        clinic_id=auth_context.clinic_id,
                        actor_user_id=auth_context.user_id,
                        actor_scope=AuditActorScope.CLINIC,
                        actor_name_snapshot=auth_context.display_name,
                        event_type=AuditEventType.STAFF_BADGE_BOUND,
                        target_type="USER",
                        target_id=result.staff.id,
                        target_is_clinic_owner=result.is_clinic_owner,
                        after_data={"badgeDisplayHint": result.badge_display_hint},
                        metadata={"source": "STAFF_CREATED"},
                    ),
                    existing_session=session,
                )

            if result.overrides_after_data:
                await self._write_audit_log_use_case.execute(
                    WriteAuditLogCommand(
                        clinic_id=auth_context.clinic_id,
                        actor_user_id=auth_context.user_id,
                        actor_scope=AuditActorScope.CLINIC,
                        actor_name_snapshot=auth_context.display_name,
                        event_type=AuditEventType.STAFF_PERMISSIONS_UPDATED,
                        target_type="USER",
                        target_id=result.staff.id,
                        target_is_clinic_owner=result.is_clinic_owner,
                        before_data={"permissionOverrides": []},
                        after_data={"permissionOverrides": result.overrides_after_data},
                    ),
                    existing_session=session,
                )

        # 6. 提交交易並回傳 201 詳情與僅顯示一次之臨時密碼
        return CreateStaffResponseDto(
            staff=result.staff,
            temporary_password=temporary_password,
        )
