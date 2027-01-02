from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.registration.dto.registration_dto import (
    CancelRegistrationRequestDto,
    CreateRegistrationRequestDto,
    RescheduleRegistrationRequestDto,
)
from medhub_api.modules.registration.enums.registration_enums import (
    QUEUE_RANK_STEP,
    TERMINAL_REGISTRATION_STATUSES,
    RegistrationStatus,
    RegistrationType,
)
from medhub_api.modules.registration.models.registration_model import RegistrationModel
from medhub_api.modules.registration.repositories.registration_repository import (
    RegistrationRepository,
)
from medhub_api.modules.registration.repositories.registration_reschedule_log_repository import (
    RegistrationRescheduleLogRepository,
)
from medhub_api.modules.registration.services.policies.reschedule_target_policy import (
    AllowAnyOpenSessionReschedulePolicy,
    RescheduleTargetContext,
    RescheduleTargetPolicy,
)
from medhub_api.modules.registration.services.policies.session_suspension_disposition_policy import (
    SessionSuspensionDispositionPolicy,
    SuspendToPendingReschedulePolicy,
)
from medhub_api.modules.registration.services.queries.registration_query_service import (
    format_optional_hhmm,
    format_session_summary_snapshot,
)
from medhub_api.modules.schedule.dto.schedule_dto import ClinicSessionDto
from medhub_api.modules.schedule.enums.schedule_enums import TAIPEI_TZ, SessionStatus


def _is_pg_constraint_violation(exc: IntegrityError, constraint_name: str, sqlstate: str) -> bool:
    orig = exc.orig
    orig_sqlstate = getattr(orig, "sqlstate", None)
    text_msg = str(orig) if orig is not None else str(exc)
    return orig_sqlstate == sqlstate or constraint_name in text_msg


def parse_hhmm(value: str) -> time:
    """解析 HH:MM 時分字串為 Python time 物件。"""
    parts = value.split(":")
    return time(hour=int(parts[0]), minute=int(parts[1]))


def today_taipei() -> date:
    """取得診所當地時區（Asia/Taipei）今日日期（對齊 02_03/D-11）。"""
    return datetime.now(TAIPEI_TZ).date()


def validate_session_not_past(target_session: ClinicSessionDto) -> None:
    """禁止對過去日期（session_date < 台北今日）新建掛號或改掛轉入；刻意放行今日超時門診（對齊 02_03/D-11）。"""
    if target_session.session_date < today_taipei():
        raise BusinessException(
            code=ErrorCode.REGISTRATION_PAST_SESSION_NOT_ALLOWED,
            message_key="errors.registration.pastSessionNotAllowed",
            status_code=409,
        )


def validate_appointment_time_in_session(
    appointment_time: time | None,
    target_session: ClinicSessionDto,
) -> None:
    """驗證選填精確預約時間點必落於目標診次半開區間 [start_time, end_time)（對齊 02_03/D-11、TC-044）。"""
    if appointment_time is None:
        return
    start_t = parse_hhmm(target_session.start_time)
    end_t = parse_hhmm(target_session.end_time)
    if not (start_t <= appointment_time < end_t):
        raise BusinessException(
            code=ErrorCode.REGISTRATION_APPOINTMENT_TIME_OUT_OF_RANGE,
            message_key="errors.registration.appointmentTimeOutOfRange",
            status_code=400,
            details={
                "startTime": target_session.start_time,
                "endTime": target_session.end_time,
            },
        )


def _registration_audit_snapshot(model: RegistrationModel) -> dict[str, object]:
    """組裝掛號營運稽核快照（嚴格零過敏原／臨床背景明文，對齊 02_03/D-10）。"""
    return {
        "sessionId": str(model.session_id),
        "patientId": str(model.patient_id),
        "sequenceNo": model.sequence_no,
        "queueRank": model.queue_rank,
        "registrationType": model.registration_type,
        "status": model.status,
        "appointmentTime": format_optional_hhmm(model.appointment_time),
        "isOverbooked": model.is_overbooked,
        "cancelReason": model.cancel_reason,
    }


def _assert_registration_mutable(model: RegistrationModel) -> RegistrationStatus:
    """驗證掛號處於看診前可異動狀態（IN_CONSULTATION 與終態皆明確擋 409，對齊 02_03/D-09、E7）。"""
    current_status = RegistrationStatus(model.status)
    if current_status == RegistrationStatus.IN_CONSULTATION:
        raise BusinessException(
            code=ErrorCode.REGISTRATION_IN_CONSULTATION_LOCKED,
            message_key="errors.registration.inConsultationLocked",
            status_code=409,
        )
    if current_status in TERMINAL_REGISTRATION_STATUSES:
        raise BusinessException(
            code=ErrorCode.REGISTRATION_TERMINAL_STATE,
            message_key="errors.registration.terminalState",
            status_code=409,
        )
    return current_status


@dataclass(frozen=True, slots=True)
class PreparedReschedulePlan:
    """改掛驗證全過後產出之不可變計畫（供 UseCase 發號後傳回 Service 寫入，避免 UseCase 接觸 ORM Model）。"""

    registration_id: UUID
    from_session_id: UUID
    from_sequence_no: int
    from_status: RegistrationStatus
    from_session_summary: str
    to_session_id: UUID
    to_session_summary: str
    new_registration_type: RegistrationType
    new_status: RegistrationStatus
    new_appointment_time: time | None
    new_checked_in_at: datetime | None
    is_overbooked: bool
    reason: str | None


class RegistrationCommandService:
    """掛號模組核心寫入領域服務（僅限本 Boundary 內部 CommandUseCase 呼叫，對齊 02_03/D-01～D-11）。"""

    def __init__(
        self,
        registration_repository: RegistrationRepository,
        reschedule_log_repository: RegistrationRescheduleLogRepository,
        reschedule_target_policy: RescheduleTargetPolicy | None = None,
        suspension_disposition_policy: SessionSuspensionDispositionPolicy | None = None,
    ) -> None:
        self._registration_repository = registration_repository
        self._reschedule_log_repository = reschedule_log_repository
        self._reschedule_target_policy: RescheduleTargetPolicy = (
            reschedule_target_policy or AllowAnyOpenSessionReschedulePolicy()
        )
        self._suspension_disposition_policy: SessionSuspensionDispositionPolicy = (
            suspension_disposition_policy or SuspendToPendingReschedulePolicy()
        )

    # -----------------------------------------------------------------------
    # 1. 雙軌建立掛號
    # -----------------------------------------------------------------------

    async def validate_create_eligibility(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        target_session: ClinicSessionDto,
        payload: CreateRegistrationRequestDto,
    ) -> bool:
        """檢核同診次防重掛與名額上限，並回傳依目標實際滿額狀態計算之 is_overbooked（對齊 02_03/D-08、TC-036、TC-037）。"""
        duplicate = await self._registration_repository.find_active_by_session_and_patient(
            session,
            clinic_id=clinic_id,
            session_id=target_session.id,
            patient_id=payload.patient_id,
        )
        if duplicate is not None:
            raise BusinessException(
                code=ErrorCode.REGISTRATION_DUPLICATE_IN_SESSION,
                message_key="errors.registration.duplicateInSession",
                status_code=409,
                details={
                    "existingRegistrationId": str(duplicate.id),
                    "existingSequenceNo": duplicate.sequence_no,
                },
            )

        active_count = await self._registration_repository.count_active_by_session(
            session,
            clinic_id=clinic_id,
            session_id=target_session.id,
        )
        if target_session.max_quota is not None and active_count >= target_session.max_quota:
            if not payload.allow_overbook:
                raise BusinessException(
                    code=ErrorCode.REGISTRATION_SESSION_FULL,
                    message_key="errors.registration.sessionFull",
                    status_code=409,
                    details={
                        "activeCount": active_count,
                        "maxQuota": target_session.max_quota,
                    },
                )
            return True
        return False

    async def create_registration(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        payload: CreateRegistrationRequestDto,
        sequence_no: int,
        is_overbooked: bool,
        actor_user_id: UUID,
        actor_name_snapshot: str,
    ) -> tuple[UUID, dict[str, object]]:
        """寫入掛號主檔並以 DB Partial Unique Index 兜底併發防重掛（對齊 02_03/D-02、D-08）。"""
        now = datetime.now(UTC)
        is_walk_in = payload.registration_type == RegistrationType.WALK_IN
        initial_status = (
            RegistrationStatus.CHECKED_IN.value if is_walk_in else RegistrationStatus.BOOKED.value
        )
        checked_in_at = now if is_walk_in else None
        clean_notes = payload.notes.strip() if payload.notes else None
        if clean_notes == "":
            clean_notes = None

        try:
            created = await self._registration_repository.create(
                session,
                clinic_id=clinic_id,
                session_id=payload.session_id,
                patient_id=payload.patient_id,
                sequence_no=sequence_no,
                queue_rank=sequence_no * QUEUE_RANK_STEP,
                registration_type=payload.registration_type.value,
                status=initial_status,
                appointment_time=None if is_walk_in else payload.appointment_time,
                is_overbooked=is_overbooked,
                notes=clean_notes,
                created_by_user_id=actor_user_id,
                created_by_name_snapshot=actor_name_snapshot,
                checked_in_at=checked_in_at,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(
                exc, "uq_registrations_active_patient_per_session", "23505"
            ):
                raise BusinessException(
                    code=ErrorCode.REGISTRATION_DUPLICATE_IN_SESSION,
                    message_key="errors.registration.duplicateInSession",
                    status_code=409,
                ) from exc
            raise

        return created.id, _registration_audit_snapshot(created)

    # -----------------------------------------------------------------------
    # 2. 併發原子跨診次改掛
    # -----------------------------------------------------------------------

    async def get_source_session_id_for_reschedule(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
        target_session_id: UUID,
    ) -> UUID:
        """預讀掛號來源診次並阻擋改掛至原同一診次（對齊 02_03/D-06）。"""
        reg = await self._registration_repository.get_by_id(
            session, clinic_id=clinic_id, registration_id=registration_id
        )
        if reg is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        if reg.session_id == target_session_id:
            raise BusinessException(
                code=ErrorCode.REGISTRATION_SAME_SESSION_RESCHEDULE,
                message_key="errors.registration.sameSessionReschedule",
                status_code=400,
            )
        return reg.session_id

    async def prepare_reschedule(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
        source_session: ClinicSessionDto,
        target_session: ClinicSessionDto,
        payload: RescheduleRegistrationRequestDto,
    ) -> PreparedReschedulePlan:
        """鎖定掛號並完成狀態機、改掛策略、非過去日期、類型／約時覆寫、防重掛與名額全檢核（失敗整交易回滾 TC-041）。"""
        reg = await self._registration_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, registration_id=registration_id
        )
        if reg is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        if reg.session_id != source_session.id:
            # 極端併發下該筆掛號已被另一請求搶先轉移，拒絕重複改掛保一致性
            raise BusinessException(
                code=ErrorCode.REGISTRATION_SAME_SESSION_RESCHEDULE
                if reg.session_id == target_session.id
                else ErrorCode.REGISTRATION_SESSION_NOT_OPEN,
                message_key="errors.registration.sameSessionReschedule"
                if reg.session_id == target_session.id
                else "errors.registration.sessionNotOpen",
                status_code=400 if reg.session_id == target_session.id else 409,
            )

        orig_status = _assert_registration_mutable(reg)

        # 走 RescheduleTargetPolicy 檢核目標診次與醫師資格（Phase 1 驗目標 OPEN；Phase 2 醫美可抽換限原醫師）
        self._reschedule_target_policy.validate_target(
            RescheduleTargetContext(
                source_session=source_session,
                target_session=target_session,
            )
        )
        validate_session_not_past(target_session)

        # 決定新掛號型別、狀態、報到時間與約時覆寫（對齊 02_03/D-06、D-11）
        orig_type = RegistrationType(reg.registration_type)
        same_day = target_session.session_date == source_session.session_date
        if orig_status == RegistrationStatus.CHECKED_IN and same_day:
            new_status = RegistrationStatus.CHECKED_IN
            new_type = orig_type
            new_checked_in_at = reg.checked_in_at or datetime.now(UTC)
        else:
            new_status = RegistrationStatus.BOOKED
            new_type = RegistrationType.APPOINTMENT
            new_checked_in_at = None

        if new_type == RegistrationType.WALK_IN and payload.appointment_time is not None:
            raise BusinessException(
                code=ErrorCode.REGISTRATION_APPOINTMENT_TIME_NOT_ALLOWED,
                message_key="errors.registration.appointmentTimeNotAllowed",
                status_code=400,
            )

        # appointmentTime 一律以本次請求覆寫（未傳清空 NULL，不把原診次舊約時帶進新診次）
        new_appointment_time = payload.appointment_time
        validate_appointment_time_in_session(new_appointment_time, target_session)

        # 驗證目標診次無同病人重複有效掛號（E4）
        duplicate = await self._registration_repository.find_active_by_session_and_patient(
            session,
            clinic_id=clinic_id,
            session_id=target_session.id,
            patient_id=reg.patient_id,
            exclude_registration_id=reg.id,
        )
        if duplicate is not None:
            raise BusinessException(
                code=ErrorCode.REGISTRATION_DUPLICATE_IN_SESSION,
                message_key="errors.registration.duplicateInSession",
                status_code=409,
                details={
                    "existingRegistrationId": str(duplicate.id),
                    "existingSequenceNo": duplicate.sequence_no,
                },
            )

        # 驗證目標診次有效人數與名額上限，並依目標實際滿額狀態重算 is_overbooked（E5、D-08）
        active_count = await self._registration_repository.count_active_by_session(
            session,
            clinic_id=clinic_id,
            session_id=target_session.id,
        )
        if target_session.max_quota is not None and active_count >= target_session.max_quota:
            if not payload.allow_overbook:
                raise BusinessException(
                    code=ErrorCode.REGISTRATION_SESSION_FULL,
                    message_key="errors.registration.sessionFull",
                    status_code=409,
                    details={
                        "activeCount": active_count,
                        "maxQuota": target_session.max_quota,
                    },
                )
            is_overbooked = True
        else:
            is_overbooked = False

        clean_reason = payload.reason.strip() if payload.reason else None
        if clean_reason == "":
            clean_reason = None

        return PreparedReschedulePlan(
            registration_id=reg.id,
            from_session_id=source_session.id,
            from_sequence_no=reg.sequence_no,
            from_status=orig_status,
            from_session_summary=format_session_summary_snapshot(source_session),
            to_session_id=target_session.id,
            to_session_summary=format_session_summary_snapshot(target_session),
            new_registration_type=new_type,
            new_status=new_status,
            new_appointment_time=new_appointment_time,
            new_checked_in_at=new_checked_in_at,
            is_overbooked=is_overbooked,
            reason=clean_reason,
        )

    async def apply_reschedule(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        plan: PreparedReschedulePlan,
        new_sequence_no: int,
        actor_user_id: UUID,
        actor_name_snapshot: str,
    ) -> tuple[dict[str, object], dict[str, object]]:
        """原地更新掛號並寫入 registration_reschedule_logs 歷史軌跡（對齊 02_03/D-06、TC-039、TC-040）。"""
        reg = await self._registration_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, registration_id=plan.registration_id
        )
        if reg is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        before_data = _registration_audit_snapshot(reg)

        try:
            updated = await self._registration_repository.save_reschedule(
                session,
                registration=reg,
                target_session_id=plan.to_session_id,
                new_sequence_no=new_sequence_no,
                new_queue_rank=new_sequence_no * QUEUE_RANK_STEP,
                new_registration_type=plan.new_registration_type.value,
                new_status=plan.new_status.value,
                new_appointment_time=plan.new_appointment_time,
                new_checked_in_at=plan.new_checked_in_at,
                is_overbooked=plan.is_overbooked,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(
                exc, "uq_registrations_active_patient_per_session", "23505"
            ):
                raise BusinessException(
                    code=ErrorCode.REGISTRATION_DUPLICATE_IN_SESSION,
                    message_key="errors.registration.duplicateInSession",
                    status_code=409,
                ) from exc
            raise

        await self._reschedule_log_repository.create(
            session,
            clinic_id=clinic_id,
            registration_id=updated.id,
            from_session_id=plan.from_session_id,
            from_sequence_no=plan.from_sequence_no,
            from_status=plan.from_status.value,
            from_session_summary_snapshot=plan.from_session_summary,
            to_session_id=plan.to_session_id,
            to_sequence_no=new_sequence_no,
            to_status=plan.new_status.value,
            to_session_summary_snapshot=plan.to_session_summary,
            is_overbooked=plan.is_overbooked,
            reason=plan.reason,
            actor_user_id=actor_user_id,
            actor_name_snapshot=actor_name_snapshot,
        )
        return before_data, _registration_audit_snapshot(updated)

    # -----------------------------------------------------------------------
    # 3. 看診前留痕退掛
    # -----------------------------------------------------------------------

    async def cancel_registration(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
        payload: CancelRegistrationRequestDto,
        actor_user_id: UUID,
        actor_name_snapshot: str,
    ) -> tuple[UUID, dict[str, object], dict[str, object]]:
        """鎖定掛號驗證看診前狀態後標記 CANCELLED 留痕（禁硬刪、號序不回填，對齊 02_03/D-09）。"""
        reg = await self._registration_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, registration_id=registration_id
        )
        if reg is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        _assert_registration_mutable(reg)
        before_data = _registration_audit_snapshot(reg)

        clean_reason = payload.reason.strip() if payload.reason else None
        if clean_reason == "":
            clean_reason = None

        updated = await self._registration_repository.mark_cancelled(
            session,
            registration=reg,
            cancelled_by_user_id=actor_user_id,
            cancelled_by_name_snapshot=actor_name_snapshot,
            cancel_reason=clean_reason,
        )
        return updated.id, before_data, _registration_audit_snapshot(updated)

    # -----------------------------------------------------------------------
    # 4. 診次停診連動處置（由 SuspendSessionRegistrationsUseCase 呼叫）
    # -----------------------------------------------------------------------

    async def suspend_session_registrations(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> int:
        """透過 SessionSuspensionDispositionPolicy 將未進診間掛號批次轉為 SUSPENDED_PENDING_RESCHEDULE（對齊 02_03/D-04、TC-031）。"""
        candidates = await self._registration_repository.list_unconsulted_for_suspension(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
        )
        plan = self._suspension_disposition_policy.plan(candidate_registrations=candidates)
        return await self._registration_repository.mark_suspended_pending_reschedule(
            session,
            registrations=plan.to_mark_pending_reschedule,
        )

    # -----------------------------------------------------------------------
    # 輔助：供 CreateRegistrationUseCase 呼叫之純驗證（避免 UseCase 邏輯分散）
    # -----------------------------------------------------------------------

    def validate_session_open_and_time(
        self,
        *,
        target_session: ClinicSessionDto,
        appointment_time: time | None,
    ) -> None:
        if target_session.status != SessionStatus.OPEN:
            raise BusinessException(
                code=ErrorCode.REGISTRATION_SESSION_NOT_OPEN,
                message_key="errors.registration.sessionNotOpen",
                status_code=409,
            )
        validate_session_not_past(target_session)
        validate_appointment_time_in_session(appointment_time, target_session)
