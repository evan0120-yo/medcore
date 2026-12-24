from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.locale import Locale
from medhub_api.modules.staff.dto.staff_dto import UpdateUserLocaleCommand
from medhub_api.modules.staff.services.commands.staff_command_service import StaffCommandService


class UpdateUserLocaleUseCase:
    """更新個人介面語系偏好（供 auth 跨 Boundary 單一交易呼叫）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        staff_command_service: StaffCommandService,
    ) -> None:
        self._uow = uow
        self._staff_command_service = staff_command_service

    async def execute(
        self,
        command: UpdateUserLocaleCommand,
        *,
        existing_session: AsyncSession | None = None,
    ) -> Locale:
        # 1. 於交易邊界內更新 users.preferred_locale
        async with self._uow.transaction(existing_session=existing_session) as session:
            return await self._staff_command_service.update_user_locale(session, command)
