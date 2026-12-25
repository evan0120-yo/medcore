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
from medhub_api.modules.clinic.enums.clinic_field_enums import FieldSettingScope
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase
from medhub_api.modules.staff.dto.staff_management_dto import (
    StaffDetailResponseDto,
    UpdateStaffRequestDto,
)
from medhub_api.modules.staff.services.commands.staff_command_service import (
    StaffCommandService,
    normalize_staff_extension_fields,
)


class UpdateStaffUseCase:
    """編輯員工資料、角色與 Hybrid RBAC 個人覆寫（1:1 對齊 01_03 開發文件流程 3）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        lock_clinic_use_case: LockClinicUseCase,
        clinic_query_service: ClinicQueryService,
        staff_command_service: StaffCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._lock_clinic_use_case = lock_clinic_use_case
        self._clinic_query_service = clinic_query_service
        self._staff_command_service = staff_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        *,
        user_id: UUID,
        payload: UpdateStaffRequestDto,
    ) -> StaffDetailResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        normalized_fields = normalize_staff_extension_fields(
            medical_license_number=payload.medical_license_number,
            controlled_drug_license_number=payload.controlled_drug_license_number,
            job_title=payload.job_title,
            employee_code=payload.employee_code,
            phone=payload.phone,
            notes=payload.notes,
        )

        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            # 1. 交易首句以 LockClinicUseCase（SELECT clinics FOR UPDATE）序列化保護 E1/E5 並讀取最新政策
            clinic = await self._lock_clinic_use_case.execute(
                auth_context.clinic_id,
                existing_session=session,
            )

            # 2. 驗證目標存在、E2 / 防提權 / 防自鎖 / E1 / E5 擴大防護 / E10 並寫入異動（未通過則回滾）
            result = await self._staff_command_service.update_staff(
                session,
                clinic_id=auth_context.clinic_id,
                actor_user_id=auth_context.user_id,
                actor_permissions=auth_context.permissions,
                target_user_id=user_id,
                payload=payload,
                normalized_fields=normalized_fields,
                allow_password_login=clinic.allow_password_login,
            )

            # 3. 驗證現行員工端欄位規則（含 medical_license_number 依新角色比對；缺漏將自動回滾交易）
            await self._clinic_query_service.validate_values_against_rules(
                auth_context.clinic_id,
                scope=FieldSettingScope.STAFF,
                values=normalized_fields.as_field_values_map(),
                roles=result.staff.roles,
                session=session,
            )

            # 4. 同交易依實際差異分項寫入稽核（無異動不寫空紀錄，對齊 D-14）
            if result.profile_changed:
                await self._write_audit_log_use_case.execute(
                    WriteAuditLogCommand(
                        clinic_id=auth_context.clinic_id,
                        actor_user_id=auth_context.user_id,
                        actor_scope=AuditActorScope.CLINIC,
                        actor_name_snapshot=auth_context.display_name,
                        event_type=AuditEventType.STAFF_UPDATED,
                        target_type="USER",
                        target_id=result.staff.id,
                        target_is_clinic_owner=result.target_is_clinic_owner,
                        before_data=result.profile_before,
                        after_data=result.profile_after,
                    ),
                    existing_session=session,
                )

            if result.roles_changed:
                await self._write_audit_log_use_case.execute(
                    WriteAuditLogCommand(
                        clinic_id=auth_context.clinic_id,
                        actor_user_id=auth_context.user_id,
                        actor_scope=AuditActorScope.CLINIC,
                        actor_name_snapshot=auth_context.display_name,
                        event_type=AuditEventType.STAFF_ROLES_UPDATED,
                        target_type="USER",
                        target_id=result.staff.id,
                        target_is_clinic_owner=result.target_is_clinic_owner,
                        before_data={"roles": result.roles_before},
                        after_data={"roles": result.roles_after},
                    ),
                    existing_session=session,
                )

            if result.permissions_changed:
                await self._write_audit_log_use_case.execute(
                    WriteAuditLogCommand(
                        clinic_id=auth_context.clinic_id,
                        actor_user_id=auth_context.user_id,
                        actor_scope=AuditActorScope.CLINIC,
                        actor_name_snapshot=auth_context.display_name,
                        event_type=AuditEventType.STAFF_PERMISSIONS_UPDATED,
                        target_type="USER",
                        target_id=result.staff.id,
                        target_is_clinic_owner=result.target_is_clinic_owner,
                        before_data={"permissionOverrides": result.permissions_before},
                        after_data={"permissionOverrides": result.permissions_after},
                    ),
                    existing_session=session,
                )

        # 5. 提交交易並回傳最新詳情（VerifySessionQueryUseCase 下次請求 0 秒套用新角色與覆寫權限）
        return result.staff
