from dataclasses import dataclass

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.account_scope import AccountScope
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.common.enums.locale import Locale
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.auth.dto.auth_dto import UpdateLocaleResponseDto
from medhub_api.modules.staff.dto.staff_dto import UpdateUserLocaleCommand
from medhub_api.modules.staff.use_cases.commands.update_user_locale_use_case import (
    UpdateUserLocaleUseCase,
)


@dataclass(frozen=True, slots=True)
class UpdateOwnLocaleCommand:
    auth_context: AuthContext
    locale: Locale


class UpdateOwnLocaleUseCase:
    """更新個人介面語系偏好並同交易寫入 LOCALE_UPDATED 稽核（對齊 D-28）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        update_user_locale_use_case: UpdateUserLocaleUseCase,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._update_user_locale_use_case = update_user_locale_use_case
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(self, command: UpdateOwnLocaleCommand) -> UpdateLocaleResponseDto:
        auth_ctx = command.auth_context
        previous_locale = auth_ctx.preferred_locale.value if auth_ctx.preferred_locale else None
        actor_scope = (
            AuditActorScope.PLATFORM
            if auth_ctx.account_scope == AccountScope.PLATFORM
            else AuditActorScope.CLINIC
        )

        # 1. 開啟單一 UnitOfWork 交易：同交易更新 users.preferred_locale 並寫入 LOCALE_UPDATED 稽核
        async with self._uow.transaction(clinic_id=auth_ctx.clinic_id) as session:
            updated_locale = await self._update_user_locale_use_case.execute(
                UpdateUserLocaleCommand(
                    user_id=auth_ctx.user_id,
                    preferred_locale=command.locale,
                ),
                existing_session=session,
            )
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_ctx.clinic_id,
                    actor_user_id=auth_ctx.user_id,
                    actor_scope=actor_scope,
                    actor_name_snapshot=auth_ctx.display_name,
                    event_type=AuditEventType.LOCALE_UPDATED,
                    target_type="USER",
                    target_id=auth_ctx.user_id,
                    target_is_clinic_owner=ClinicRole.CLINIC_OWNER in auth_ctx.roles,
                    before_data={"preferredLocale": previous_locale},
                    after_data={"preferredLocale": updated_locale.value},
                ),
                existing_session=session,
            )

        # 2. 回傳更新後之個人語系與實際生效語系
        return UpdateLocaleResponseDto(
            preferred_locale=updated_locale,
            effective_locale=updated_locale,
        )
