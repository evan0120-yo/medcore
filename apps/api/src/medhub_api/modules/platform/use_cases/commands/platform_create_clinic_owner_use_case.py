from dataclasses import dataclass

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.password_hasher import PasswordHasher
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.clinic.services.queries.clinic_query_service import ClinicQueryService
from medhub_api.modules.platform.dto.platform_dto import CreateClinicOwnerResponseDto
from medhub_api.modules.platform.services.commands.platform_command_service import (
    PlatformCommandService,
)
from medhub_api.modules.staff.dto.staff_dto import CreateClinicOwnerCommand
from medhub_api.modules.staff.use_cases.commands.create_clinic_owner_use_case import (
    CreateClinicOwnerUseCase,
)


@dataclass(frozen=True, slots=True)
class PlatformCreateClinicOwnerCommand:
    auth_context: AuthContext
    email: str
    display_name: str


class PlatformCreateClinicOwnerUseCase:
    """平台管理員建立診所負責人流程（1:1 對齊 01_02 開發文件流程 4，對齊 D-17、D-30）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        clinic_query_service: ClinicQueryService,
        password_hasher: PasswordHasher,
        platform_command_service: PlatformCommandService,
        create_clinic_owner_use_case: CreateClinicOwnerUseCase,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._clinic_query_service = clinic_query_service
        self._password_hasher = password_hasher
        self._platform_command_service = platform_command_service
        self._create_clinic_owner_use_case = create_clinic_owner_use_case
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self, command: PlatformCreateClinicOwnerCommand
    ) -> CreateClinicOwnerResponseDto:
        # 1. 查詢預設單診所主檔（ClinicQueryService）
        clinic = await self._clinic_query_service.get_default_clinic()

        # 2. 產生密碼學安全 12 碼無混淆一次性臨時密碼並於 thread pool 計算 Argon2id 雜湊
        temporary_password = self._password_hasher.generate_temporary_password(length=12)
        password_hash = await self._password_hasher.hash_password(temporary_password)

        # 3. 開啟單一 UnitOfWork 交易：同交易建立負責人並寫入帶 clinic_id 之 PLATFORM_OWNER_CREATED 稽核
        async with self._uow.transaction(clinic_id=clinic.id) as session:
            owner_summary = await self._create_clinic_owner_use_case.execute(
                CreateClinicOwnerCommand(
                    clinic_id=clinic.id,
                    email=command.email,
                    display_name=command.display_name,
                    password_hash=password_hash,
                ),
                existing_session=session,
            )
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=clinic.id,
                    actor_user_id=command.auth_context.user_id,
                    actor_scope=AuditActorScope.PLATFORM,
                    actor_name_snapshot=command.auth_context.display_name,
                    event_type=AuditEventType.PLATFORM_OWNER_CREATED,
                    target_type="USER",
                    target_id=owner_summary.id,
                    target_is_clinic_owner=True,
                    after_data={
                        "email": owner_summary.email,
                        "displayName": owner_summary.display_name,
                        "roles": ["CLINIC_OWNER"],
                        "mustChangePassword": True,
                    },
                    metadata={"clinicName": clinic.name},
                ),
                existing_session=session,
            )

        # 4. 回傳新負責人資料與僅顯示一次之 temporaryPassword（絕不落庫明文或寫進稽核）
        return CreateClinicOwnerResponseDto(
            owner=self._platform_command_service.to_owner_dto(owner_summary),
            temporary_password=temporary_password,
        )
