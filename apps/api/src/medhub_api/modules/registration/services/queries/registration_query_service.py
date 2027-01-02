from collections.abc import Sequence
from datetime import date, time
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.security.auth_context import AuthContext
from medhub_api.common.security.permissions import Permission
from medhub_api.modules.patient.dto.patient_dto import PatientSummaryDto
from medhub_api.modules.patient.services.queries.patient_query_service import PatientQueryService
from medhub_api.modules.registration.dto.registration_dto import (
    RegistrationDetailResponseDto,
    RegistrationItemDto,
    RegistrationListResponseDto,
    RegistrationRescheduleLogDto,
    RegistrationSessionListResponseDto,
    RegistrationSessionSummaryDto,
)
from medhub_api.modules.registration.enums.registration_enums import (
    MAX_REGISTRATION_DATE_RANGE_DAYS,
    RegistrationStatus,
    RegistrationType,
    VisitType,
)
from medhub_api.modules.registration.models.registration_model import RegistrationModel
from medhub_api.modules.registration.models.registration_reschedule_log_model import (
    RegistrationRescheduleLogModel,
)
from medhub_api.modules.registration.repositories.registration_repository import (
    RegistrationRepository,
    SessionRegistrationAggregate,
)
from medhub_api.modules.registration.repositories.registration_reschedule_log_repository import (
    RegistrationRescheduleLogRepository,
)
from medhub_api.modules.registration.services.policies.visit_type_classifier_policy import (
    ClinicWideCompletedVisitPolicy,
    VisitTypeClassifierPolicy,
    VisitTypeContext,
)
from medhub_api.modules.schedule.dto.schedule_dto import ClinicSessionDto, format_hhmm
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    SessionRegistrationCounts,
)
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    ScheduleQueryService,
)


def validate_registration_date_range(start_date: date, end_date: date) -> None:
    """驗證掛號查詢起訖日期區間須滿足 endDate >= startDate 且不超過 90 天（對齊 02_03/D-11）。"""
    if end_date < start_date:
        raise BusinessException(
            code=ErrorCode.REGISTRATION_DATE_RANGE_INVALID,
            message_key="errors.registration.dateRangeInvalid",
            status_code=400,
        )
    days_span = (end_date - start_date).days + 1
    if days_span > MAX_REGISTRATION_DATE_RANGE_DAYS:
        raise BusinessException(
            code=ErrorCode.REGISTRATION_DATE_RANGE_INVALID,
            message_key="errors.registration.dateRangeInvalid",
            status_code=400,
            details={"maxDays": MAX_REGISTRATION_DATE_RANGE_DAYS, "requestedDays": days_span},
        )


def format_session_summary_snapshot(clinic_session: ClinicSessionDto) -> str:
    """組合供改掛軌跡表保存的診次文字快照（例：2027-01-04 晚診 1 診（王明德））。"""
    return (
        f"{clinic_session.session_date.isoformat()} "
        f"{clinic_session.shift_name_snapshot} "
        f"{clinic_session.room_name_snapshot}（{clinic_session.practitioner_name_snapshot}）"
    )


def format_optional_hhmm(value: time | None) -> str | None:
    return format_hhmm(value) if value is not None else None


def to_reschedule_log_dto(model: RegistrationRescheduleLogModel) -> RegistrationRescheduleLogDto:
    return RegistrationRescheduleLogDto(
        id=model.id,
        from_session_id=model.from_session_id,
        from_sequence_no=model.from_sequence_no,
        from_status=RegistrationStatus(model.from_status),
        from_session_summary_snapshot=model.from_session_summary_snapshot,
        to_session_id=model.to_session_id,
        to_sequence_no=model.to_sequence_no,
        to_status=RegistrationStatus(model.to_status),
        to_session_summary_snapshot=model.to_session_summary_snapshot,
        is_overbooked=model.is_overbooked,
        reason=model.reason,
        actor_user_id=model.actor_user_id,
        actor_name_snapshot=model.actor_name_snapshot,
        created_at=model.created_at,
    )


def build_registration_item_dto(
    *,
    model: RegistrationModel,
    patient: PatientSummaryDto,
    clinic_session: ClinicSessionDto,
    visit_type: VisitType,
) -> RegistrationItemDto:
    """組裝單筆掛號 DTO（嚴守防窺零明文＋未看診動態跟隨診次主診／已進診鎖定歷史醫師，對齊 02_03/D-02、D-10）。"""
    practitioner_locked = model.actual_practitioner_id is not None
    if practitioner_locked and model.actual_practitioner_id is not None:
        effective_prac_id = model.actual_practitioner_id
        effective_prac_name = (
            model.actual_practitioner_name_snapshot or clinic_session.practitioner_name_snapshot
        )
        effective_prac_role = (
            model.actual_practitioner_role_snapshot or clinic_session.practitioner_role_snapshot
        )
    else:
        effective_prac_id = clinic_session.practitioner_id
        effective_prac_name = clinic_session.practitioner_name_snapshot
        effective_prac_role = clinic_session.practitioner_role_snapshot

    return RegistrationItemDto(
        id=model.id,
        session_id=model.session_id,
        sequence_no=model.sequence_no,
        queue_rank=model.queue_rank,
        registration_type=RegistrationType(model.registration_type),
        status=RegistrationStatus(model.status),
        appointment_time=format_optional_hhmm(model.appointment_time),
        is_overbooked=model.is_overbooked,
        visit_type=visit_type,
        notes=model.notes,
        patient_id=patient.id,
        patient_chart_no=patient.chart_no,
        patient_name=patient.name,
        patient_gender=patient.gender,
        patient_birth_date=patient.birth_date,
        patient_phone=patient.phone,
        has_clinical_alert=patient.has_clinical_alert,
        patient_allergy_status=patient.allergy_status,
        session_date=clinic_session.session_date,
        room_id=clinic_session.room_id,
        room_name_snapshot=clinic_session.room_name_snapshot,
        shift_name_snapshot=clinic_session.shift_name_snapshot,
        start_time=clinic_session.start_time,
        end_time=clinic_session.end_time,
        session_status=clinic_session.status,
        session_suspend_reason=clinic_session.suspend_reason,
        effective_practitioner_id=effective_prac_id,
        effective_practitioner_name=effective_prac_name,
        effective_practitioner_role=effective_prac_role,
        practitioner_locked=practitioner_locked,
        checked_in_at=model.checked_in_at,
        suspended_at=model.suspended_at,
        cancelled_at=model.cancelled_at,
        cancel_reason=model.cancel_reason,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


class RegistrationQueryService:
    """掛號模組唯讀查詢與防窺組裝服務（供本模組與未來 02_04/03/06 安全跨 Boundary 匯入，對齊 02_03/D-01）。"""

    def __init__(
        self,
        uow: UnitOfWork | None,
        registration_repository: RegistrationRepository,
        reschedule_log_repository: RegistrationRescheduleLogRepository,
        schedule_query_service: ScheduleQueryService | None = None,
        patient_query_service: PatientQueryService | None = None,
        visit_type_policy: VisitTypeClassifierPolicy | None = None,
    ) -> None:
        self._uow = uow
        self._registration_repository = registration_repository
        self._reschedule_log_repository = reschedule_log_repository
        self._schedule_query_service = schedule_query_service
        self._patient_query_service = patient_query_service
        self._visit_type_policy: VisitTypeClassifierPolicy = (
            visit_type_policy or ClinicWideCompletedVisitPolicy(registration_repository)
        )

    def _require_uow(self) -> UnitOfWork:
        assert self._uow is not None, (
            "RegistrationQueryService requires UnitOfWork when session is None"
        )
        return self._uow

    async def get_session_lifecycle_counts(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> SessionRegistrationCounts:
        """供 SessionRegistrationLifecyclePort 同交易查詢單一診次掛號分布統計（對齊 02_03/D-01～D-03）。"""
        agg_map = await self._registration_repository.aggregate_counts_by_session_ids(
            session, clinic_id=clinic_id, session_ids=[session_id]
        )
        agg = agg_map.get(session_id, SessionRegistrationAggregate())
        return SessionRegistrationCounts(
            in_consultation_count=agg.in_consultation_count,
            pending_unconsulted_count=agg.pending_unconsulted_count,
            completed_count=agg.completed_count,
        )

    async def enrich_sessions_with_stats(
        self,
        *,
        clinic_id: UUID,
        sessions: Sequence[ClinicSessionDto],
        session: AsyncSession | None = None,
    ) -> RegistrationSessionListResponseDto:
        """單次 GROUP BY 聚合各診次即時有效人數、剩餘名額與滿額狀態（對齊 02_03/D-08、API #3）。"""
        if not sessions:
            return RegistrationSessionListResponseDto(items=[])
        session_ids = [s.id for s in sessions]
        if session is not None:
            agg_map = await self._registration_repository.aggregate_counts_by_session_ids(
                session, clinic_id=clinic_id, session_ids=session_ids
            )
        else:
            async with self._require_uow().read_session(clinic_id=clinic_id) as read_session:
                agg_map = await self._registration_repository.aggregate_counts_by_session_ids(
                    read_session, clinic_id=clinic_id, session_ids=session_ids
                )

        items: list[RegistrationSessionSummaryDto] = []
        for s in sessions:
            agg = agg_map.get(s.id, SessionRegistrationAggregate())
            if s.max_quota is None:
                remaining_quota: int | None = None
                is_full = False
            else:
                remaining_quota = max(0, s.max_quota - agg.active_count)
                is_full = agg.active_count >= s.max_quota
            items.append(
                RegistrationSessionSummaryDto(
                    id=s.id,
                    session_date=s.session_date,
                    room_id=s.room_id,
                    room_name_snapshot=s.room_name_snapshot,
                    shift_template_id=s.shift_template_id,
                    shift_name_snapshot=s.shift_name_snapshot,
                    start_time=s.start_time,
                    end_time=s.end_time,
                    starts_at=s.starts_at,
                    ends_at=s.ends_at,
                    practitioner_id=s.practitioner_id,
                    practitioner_name_snapshot=s.practitioner_name_snapshot,
                    practitioner_role_snapshot=s.practitioner_role_snapshot,
                    max_quota=s.max_quota,
                    next_sequence_no=s.next_sequence_no,
                    status=s.status,
                    notes=s.notes,
                    suspended_at=s.suspended_at,
                    suspend_reason=s.suspend_reason,
                    active_count=agg.active_count,
                    remaining_quota=remaining_quota,
                    is_full=is_full,
                    pending_reschedule_count=agg.pending_reschedule_count,
                    in_consultation_count=agg.in_consultation_count,
                    completed_count=agg.completed_count,
                )
            )
        return RegistrationSessionListResponseDto(items=items)

    async def list_registrations(
        self,
        *,
        clinic_id: UUID,
        session_id: UUID | None = None,
        patient_id: UUID | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        statuses: Sequence[RegistrationStatus] | None = None,
        keyword: str | None = None,
        session: AsyncSession | None = None,
    ) -> RegistrationListResponseDto:
        """查詢掛號清單／停診待改約聯絡清單（防窺零明文、策略判定初／複診、動態／鎖定醫師與固定排序）。"""
        if session is not None:
            return await self._list_registrations_in_session(
                session,
                clinic_id=clinic_id,
                session_id=session_id,
                patient_id=patient_id,
                start_date=start_date,
                end_date=end_date,
                statuses=statuses,
                keyword=keyword,
            )
        async with self._require_uow().read_session(clinic_id=clinic_id) as read_session:
            return await self._list_registrations_in_session(
                read_session,
                clinic_id=clinic_id,
                session_id=session_id,
                patient_id=patient_id,
                start_date=start_date,
                end_date=end_date,
                statuses=statuses,
                keyword=keyword,
            )

    async def _list_registrations_in_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID | None,
        patient_id: UUID | None,
        start_date: date | None,
        end_date: date | None,
        statuses: Sequence[RegistrationStatus] | None,
        keyword: str | None,
    ) -> RegistrationListResponseDto:
        assert self._schedule_query_service is not None
        assert self._patient_query_service is not None

        filter_session_ids: list[UUID] | None = None
        if session_id is None and (start_date is not None or end_date is not None):
            filter_session_ids = await self._schedule_query_service.list_session_ids_by_date_range(
                clinic_id=clinic_id,
                start_date=start_date,
                end_date=end_date,
                session=session,
            )
            if not filter_session_ids:
                return RegistrationListResponseDto(items=[])

        filter_patient_ids: list[UUID] | None = None
        if keyword is not None and keyword.strip():
            filter_patient_ids = await self._patient_query_service.search_patient_ids_by_keyword(
                clinic_id=clinic_id,
                keyword=keyword.strip(),
                session=session,
            )
            if not filter_patient_ids:
                return RegistrationListResponseDto(items=[])

        models = await self._registration_repository.list_by_filters(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
            session_ids=filter_session_ids,
            patient_id=patient_id,
            patient_ids=filter_patient_ids,
            statuses=statuses,
        )
        if not models:
            return RegistrationListResponseDto(items=[])

        sessions_map = await self._schedule_query_service.get_sessions_by_ids(
            clinic_id=clinic_id,
            session_ids=[m.session_id for m in models],
            session=session,
        )
        patients_map = await self._patient_query_service.list_patient_summaries_by_ids(
            clinic_id=clinic_id,
            patient_ids=[m.patient_id for m in models],
            session=session,
        )

        # 批次呼叫 VisitTypeClassifierPolicy 判定初／複診（已結案讀快照，未結案動態判有無 COMPLETED，TC-038）
        valid_pairs: list[tuple[RegistrationModel, PatientSummaryDto, ClinicSessionDto]] = []
        contexts: list[VisitTypeContext] = []
        for model in models:
            patient_dto = patients_map.get(model.patient_id)
            session_dto = sessions_map.get(model.session_id)
            if patient_dto is None or session_dto is None:
                continue
            valid_pairs.append((model, patient_dto, session_dto))
            contexts.append(
                VisitTypeContext(
                    clinic_id=clinic_id,
                    patient_id=model.patient_id,
                    session_id=model.session_id,
                    room_id=session_dto.room_id,
                    practitioner_id=model.actual_practitioner_id or session_dto.practitioner_id,
                    existing_snapshot=VisitType(model.visit_type_snapshot)
                    if model.visit_type_snapshot is not None
                    else None,
                )
            )

        visit_types = await self._visit_type_policy.classify_batch(session, contexts)
        dtos = [
            build_registration_item_dto(
                model=model,
                patient=patient_dto,
                clinic_session=session_dto,
                visit_type=visit_type,
            )
            for (model, patient_dto, session_dto), visit_type in zip(
                valid_pairs, visit_types, strict=True
            )
        ]

        # 固定排序口徑（對齊 02_03/D-11）：單診次依候診順位／號序升冪；跨診次／待改約清單依診次日期／時段／號序升冪
        if session_id is not None:
            dtos.sort(key=lambda item: (item.queue_rank, item.sequence_no, item.created_at))
        else:
            dtos.sort(
                key=lambda item: (
                    item.session_date,
                    item.start_time,
                    item.sequence_no,
                    item.created_at,
                )
            )
        return RegistrationListResponseDto(items=dtos)

    async def get_registration_item_by_id(
        self,
        *,
        clinic_id: UUID,
        registration_id: UUID,
        session: AsyncSession | None = None,
    ) -> RegistrationItemDto:
        if session is not None:
            return await self._load_registration_item(
                session, clinic_id=clinic_id, registration_id=registration_id
            )
        async with self._require_uow().read_session(clinic_id=clinic_id) as read_session:
            return await self._load_registration_item(
                read_session, clinic_id=clinic_id, registration_id=registration_id
            )

    async def _load_registration_item(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
    ) -> RegistrationItemDto:
        assert self._schedule_query_service is not None
        assert self._patient_query_service is not None

        model = await self._registration_repository.get_by_id(
            session, clinic_id=clinic_id, registration_id=registration_id
        )
        if model is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        clinic_session = await self._schedule_query_service.get_session_by_id(
            clinic_id=clinic_id, session_id=model.session_id, session=session
        )
        if clinic_session is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        patient = await self._patient_query_service.get_patient_summary_by_id(
            clinic_id=clinic_id, patient_id=model.patient_id, session=session
        )
        visit_type = await self._visit_type_policy.classify(
            session,
            VisitTypeContext(
                clinic_id=clinic_id,
                patient_id=model.patient_id,
                session_id=model.session_id,
                room_id=clinic_session.room_id,
                practitioner_id=model.actual_practitioner_id or clinic_session.practitioner_id,
                existing_snapshot=VisitType(model.visit_type_snapshot)
                if model.visit_type_snapshot is not None
                else None,
            ),
        )
        return build_registration_item_dto(
            model=model,
            patient=patient,
            clinic_session=clinic_session,
            visit_type=visit_type,
        )

    async def get_registration_detail(
        self,
        *,
        clinic_id: UUID,
        registration_id: UUID,
        auth_context: AuthContext,
        session: AsyncSession | None = None,
    ) -> RegistrationDetailResponseDto:
        """取得單筆掛號詳情、改掛軌跡與登入者前端能力顯隱旗標（對齊 02_03/D-06、D-10、TC-017）。"""
        if session is not None:
            return await self._load_registration_detail(
                session,
                clinic_id=clinic_id,
                registration_id=registration_id,
                auth_context=auth_context,
            )
        async with self._require_uow().read_session(clinic_id=clinic_id) as read_session:
            return await self._load_registration_detail(
                read_session,
                clinic_id=clinic_id,
                registration_id=registration_id,
                auth_context=auth_context,
            )

    async def _load_registration_detail(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        registration_id: UUID,
        auth_context: AuthContext,
    ) -> RegistrationDetailResponseDto:
        item = await self._load_registration_item(
            session, clinic_id=clinic_id, registration_id=registration_id
        )
        logs = await self._reschedule_log_repository.list_by_registration_id(
            session, clinic_id=clinic_id, registration_id=registration_id
        )

        perms = auth_context.permissions
        can_manage_registration = Permission.REGISTRATION_MANAGE in perms
        can_edit_allergies = Permission.ALLERGY_EDIT in perms
        can_view_allergies = Permission.ALLERGY_READ in perms or can_edit_allergies
        can_edit_clinical_background = Permission.CLINICAL_BACKGROUND_EDIT in perms
        can_view_clinical_background = (
            can_edit_clinical_background or Permission.ENCOUNTER_READ in perms
        )

        return RegistrationDetailResponseDto(
            item=item,
            reschedule_logs=[to_reschedule_log_dto(log) for log in logs],
            can_manage_registration=can_manage_registration,
            can_view_clinical_background=can_view_clinical_background,
            can_edit_clinical_background=can_edit_clinical_background,
            can_view_allergies=can_view_allergies,
            can_edit_allergies=can_edit_allergies,
        )
