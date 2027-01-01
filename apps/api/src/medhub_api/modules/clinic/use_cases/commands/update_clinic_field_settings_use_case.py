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
    ClinicFieldSettingsResponseDto,
    UpdateClinicFieldSettingsRequestDto,
)
from medhub_api.modules.clinic.services.commands.clinic_command_service import (
    ClinicCommandService,
    normalize_and_validate_field_settings_items,
)


class UpdateClinicFieldSettingsUseCase:
    """整批更新預置擴充欄位顯示／必填規則（API #4，含 20 欄白名單、管藥永選填與隱藏禁必填 400 防呆，對齊 02_01/D-08）。"""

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
        payload: UpdateClinicFieldSettingsRequestDto,
    ) -> ClinicFieldSettingsResponseDto:
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 1. 驗證 20 欄白名單無重複、管藥執照禁設必填，並對隱藏＋必填矛盾組合嚴格回 400（TC-007）
        normalized_rows = normalize_and_validate_field_settings_items(payload.items)

        # 2. 開啟單一 UnitOfWork 交易：留存舊規則並整批 Upsert 至 clinic_field_settings
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            (
                result_dto,
                before_data,
                after_data,
            ) = await self._clinic_command_service.update_field_settings(
                session,
                clinic_id=auth_context.clinic_id,
                rows=normalized_rows,
            )

            # 3. 同一交易內寫入高敏感 CLINIC_FIELD_SETTINGS_UPDATED 安全稽核（僅負責人可見）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.CLINIC_FIELD_SETTINGS_UPDATED,
                    target_type="CLINIC",
                    target_id=auth_context.clinic_id,
                    target_is_clinic_owner=False,
                    before_data=before_data,
                    after_data=after_data,
                ),
                existing_session=session,
            )

        # 4. 提交交易並回傳最新欄位規則
        return result_dto
