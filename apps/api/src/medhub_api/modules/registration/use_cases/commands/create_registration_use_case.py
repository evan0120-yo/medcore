from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.modules.audit.dto.audit_log_dto import WriteAuditLogCommand
from medhub_api.modules.audit.enums.audit_event_type import AuditActorScope, AuditEventType
from medhub_api.modules.audit.use_cases.commands.write_audit_log_use_case import (
    WriteAuditLogUseCase,
)
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService
from medhub_api.modules.registration.dto.registration_dto import (
    CreateRegistrationRequestDto,
    RegistrationItemDto,
)
from medhub_api.modules.registration.enums.registration_enums import RegistrationType
from medhub_api.modules.registration.services.commands.registration_command_service import (
    RegistrationCommandService,
)
from medhub_api.modules.registration.services.queries.registration_query_service import (
    RegistrationQueryService,
)
from medhub_api.modules.schedule.use_cases.commands.lock_and_allocate_session_sequence_use_case import (
    LockAndAllocateSessionSequenceUseCase,
)


class CreateRegistrationUseCase:
    """雙軌建立掛號流程（預約／現場、額滿加號與原子發號，對齊 02_03 API #6、流程 A、TC-035～038、TC-042、TC-044）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        lock_and_allocate_use_case: LockAndAllocateSessionSequenceUseCase,
        patient_query_service: PatientQueryService,
        registration_command_service: RegistrationCommandService,
        registration_query_service: RegistrationQueryService,
        write_audit_log_use_case: WriteAuditLogUseCase,
    ) -> None:
        self._uow = uow
        self._lock_and_allocate_use_case = lock_and_allocate_use_case
        self._patient_query_service = patient_query_service
        self._registration_command_service = registration_command_service
        self._registration_query_service = registration_query_service
        self._write_audit_log_use_case = write_audit_log_use_case

    async def execute(
        self,
        auth_context: AuthContext,
        payload: CreateRegistrationRequestDto,
    ) -> RegistrationItemDto:
        # 1. 防衛性檢查診所歸屬
        if auth_context.clinic_id is None:
            raise BusinessException(
                code=ErrorCode.FORBIDDEN,
                message_key="errors.auth.forbidden",
                status_code=403,
            )

        # 2. 預檢雙軌參數規則：現場掛號（WALK_IN）嚴禁傳入精確預約時間（TC-044）
        if (
            payload.registration_type == RegistrationType.WALK_IN
            and payload.appointment_time is not None
        ):
            raise BusinessException(
                code=ErrorCode.REGISTRATION_APPOINTMENT_TIME_NOT_ALLOWED,
                message_key="errors.registration.appointmentTimeNotAllowed",
                status_code=400,
            )

        # 3. 開啟單一 UnitOfWork 交易：鎖診次、驗資格與名額、UseCase 層發號、寫入與記稽核
        async with self._uow.transaction(clinic_id=auth_context.clinic_id) as session:
            # 3a. [UseCase] 透過 LockAndAllocateSessionSequenceUseCase 鎖定目標診次行（404）
            locked_sessions = await self._lock_and_allocate_use_case.lock_sessions_ordered(
                session,
                clinic_id=auth_context.clinic_id,
                session_ids=[payload.session_id],
            )
            target_session = locked_sessions[payload.session_id]

            # 3b. 驗證目標診次必為 OPEN、非過去日期（放行今日超時）且約時落於 [start_time, end_time)
            self._registration_command_service.validate_session_open_and_time(
                target_session=target_session,
                appointment_time=payload.appointment_time,
            )

            # 3c. 跨 Boundary 透過 PatientQueryService 驗證病人存在於本診所（404）
            await self._patient_query_service.get_patient_summary_by_id(
                clinic_id=auth_context.clinic_id,
                patient_id=payload.patient_id,
                session=session,
            )

            # 3d. 檢核同診次防重掛（TC-036）與名額上限（TC-037），計算真實超額 is_overbooked
            is_overbooked = await self._registration_command_service.validate_create_eligibility(
                session,
                clinic_id=auth_context.clinic_id,
                target_session=target_session,
                payload=payload,
            )

            # 3e. [UseCase] 驗證全過後於 UseCase 層原子遞增 next_sequence_no += 1（嚴守跨模組寫入不越層，TC-042）
            sequence_no = await self._lock_and_allocate_use_case.allocate_next_sequence(
                session,
                clinic_id=auth_context.clinic_id,
                session_id=target_session.id,
            )

            # 3f. 寫入 registrations（含 DB Partial Unique Index 衝突兜底）
            created_id, after_data = await self._registration_command_service.create_registration(
                session,
                clinic_id=auth_context.clinic_id,
                payload=payload,
                sequence_no=sequence_no,
                is_overbooked=is_overbooked,
                actor_user_id=auth_context.user_id,
                actor_name_snapshot=auth_context.display_name,
            )

            # 3g. 同交易寫入 REGISTRATION_CREATED 安全稽核（零臨床明文，對齊 02_03/D-10）
            await self._write_audit_log_use_case.execute(
                WriteAuditLogCommand(
                    clinic_id=auth_context.clinic_id,
                    actor_user_id=auth_context.user_id,
                    actor_scope=AuditActorScope.CLINIC,
                    actor_name_snapshot=auth_context.display_name,
                    event_type=AuditEventType.REGISTRATION_CREATED,
                    target_type="REGISTRATION",
                    target_id=created_id,
                    target_is_clinic_owner=False,
                    before_data=None,
                    after_data=after_data,
                    metadata={
                        "sessionId": str(target_session.id),
                        "patientId": str(payload.patient_id),
                        "sequenceNo": sequence_no,
                        "registrationType": payload.registration_type.value,
                        "isOverbooked": is_overbooked,
                    },
                ),
                existing_session=session,
            )

            # 4. 透過 VisitTypeClassifierPolicy 判定初／複診並組裝回傳 201 RegistrationItemDto（TC-038）
            return await self._registration_query_service.get_registration_item_by_id(
                clinic_id=auth_context.clinic_id,
                registration_id=created_id,
                session=session,
            )
