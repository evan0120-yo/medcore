from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.clinic.dto.clinic_settings_dto import (
    ClinicPoliciesResponseDto,
    UpdateClinicPoliciesRequestDto,
)
from medhub_api.modules.clinic.services.commands.clinic_command_service import ClinicCommandService
from medhub_api.modules.clinic.use_cases.commands.lock_clinic_use_case import LockClinicUseCase
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


class UpdateClinicPoliciesUseCase:
    """更新高權限政策開關（1:1 對齊 01_03 開發文件流程 1，含 E3/E4 防鎖死與 FOR UPDATE 併發鎖）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        lock_clinic_use_case: LockClinicUseCase,
        clinic_command_service: ClinicCommandService,
        staff_query_service: StaffQueryService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._lock_clinic_use_case = lock_clinic_use_case
        self._clinic_command_service = clinic_command_service
        self._staff_query_service = staff_query_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        payload: UpdateClinicPoliciesRequestDto,
    ) -> ClinicPoliciesResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            # 1. 交易開頭第一條 SQL 執行 SELECT ... FROM clinics FOR UPDATE 取得診所排他行鎖（對齊 D-06）
            await self._lock_clinic_use_case.execute(
                auth_context.clinic_id,
                existing_session=session,
            )

            # 2. 驗證 E3：allow_password_login 與 allow_badge_login 不可同時關閉
            if not payload.allow_password_login and not payload.allow_badge_login:
                raise BusinessException(
                    code=ErrorCode.AT_LEAST_ONE_LOGIN_METHOD_REQUIRED,
                    message_key="errors.clinic.atLeastOneLoginMethodRequired",
                    status_code=400,
                )

            # 3. 查詢有效負責人與已綁員工卡有效負責人人數，若關閉帳密且 < 1 則拋 E4 防鎖死
            active_owner_count = await self._staff_query_service.count_active_owners(
                auth_context.clinic_id,
                session=session,
            )
            active_badged_owner_count = await self._staff_query_service.count_active_badged_owners(
                auth_context.clinic_id,
                session=session,
            )

            # 4. 留存 4 項政策 before_data，檢核 E4 並更新 clinics 政策欄位
            (
                snapshot,
                before_data,
                after_data,
            ) = await self._clinic_command_service.validate_and_update_policies(
                session,
                clinic_id=auth_context.clinic_id,
                allow_password_login=payload.allow_password_login,
                allow_badge_login=payload.allow_badge_login,
                outpatient_workflow_mode=payload.outpatient_workflow_mode,
                allow_doctor_edit_vital_signs=payload.allow_doctor_edit_vital_signs,
                active_badged_owner_count=active_badged_owner_count,
            )

            # 5. 同一交易內寫入高敏感 CLINIC_POLICY_UPDATED 稽核（僅負責人可查）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.CLINIC_POLICY_UPDATED,
                    target_type="CLINIC",
                    target_id=auth_context.clinic_id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                ),
                existing_session=session,
            )

        # 6. 提交交易（原子釋放 FOR UPDATE 行鎖），回傳最新政策與安全指標
        return ClinicPoliciesResponseDto(
            allow_password_login=snapshot.allow_password_login,
            allow_badge_login=snapshot.allow_badge_login,
            outpatient_workflow_mode=snapshot.outpatient_workflow_mode,
            allow_doctor_edit_vital_signs=snapshot.allow_doctor_edit_vital_signs,
            active_owner_count=active_owner_count,
            active_badged_owner_count=active_badged_owner_count,
            updated_at=snapshot.updated_at,
        )
