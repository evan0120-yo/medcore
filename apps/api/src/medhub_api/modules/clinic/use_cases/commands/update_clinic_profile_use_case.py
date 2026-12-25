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
    ClinicProfileResponseDto,
    UpdateClinicProfileRequestDto,
)
from medhub_api.modules.clinic.services.commands.clinic_command_service import ClinicCommandService


class UpdateClinicProfileUseCase:
    """更新診所基本資料與預設語系（API #2，單一交易寫入 CLINIC_PROFILE_UPDATED 稽核，對齊 D-02、D-04）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_command_service: ClinicCommandService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._clinic_command_service = clinic_command_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        payload: UpdateClinicProfileRequestDto,
    ) -> ClinicProfileResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 驗證核心 4 欄非空合法、醫事機構代碼 10 碼英數字與其餘擴充欄位長度上限
        normalized = self._clinic_command_service.normalize_and_validate_profile(payload)

        # 2. 開啟單一 UnitOfWork 交易：檢核診所端必填欄位規則、更新 clinics 主檔並同交易寫入稽核
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            (
                result_dto,
                before_data,
                after_data,
            ) = await self._clinic_command_service.update_clinic_profile(
                session,
                clinic_id=auth_context.clinic_id,
                normalized=normalized,
            )

            # 3. 同一交易內寫入 CLINIC_PROFILE_UPDATED 安全稽核（含 before/after 前後值）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.CLINIC_PROFILE_UPDATED,
                    target_type="CLINIC",
                    target_id=auth_context.clinic_id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                ),
                existing_session=session,
            )

        # 4. 提交交易並回傳最新 ClinicProfileResponseDto
        return result_dto
