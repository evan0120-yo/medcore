from collections.abc import Sequence
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.schedule.dto.schedule_dto import (
    ApplyWeeklyTemplatesResponseDto,
    ClinicRoomDto,
    ClinicSessionDto,
    ClinicSessionMutationResponseDto,
    CreateRoomRequestDto,
    CreateSessionRequestDto,
    CreateShiftTemplateRequestDto,
    CreateWeeklyTemplateRequestDto,
    PractitionerOverlapWarningDto,
    ShiftTemplateListResponseDto,
    ShiftTemplateMutationResponseDto,
    SkippedWeeklyTemplateItemDto,
    SubstituteSessionPractitionerRequestDto,
    SuspendSessionRequestDto,
    UpdateRoomRequestDto,
    UpdateSessionRequestDto,
    UpdateShiftOverlapPrioritiesRequestDto,
    UpdateShiftTemplateRequestDto,
    UpdateWeeklyTemplateRequestDto,
    WeeklyScheduleTemplateMutationResponseDto,
    format_hhmm,
)
from medhub_api.modules.schedule.enums.schedule_enums import (
    SessionStatus,
    WeeklyTemplateApplySkipReason,
)
from medhub_api.modules.schedule.models.clinic_room_model import ClinicRoomModel
from medhub_api.modules.schedule.models.clinic_session_model import ClinicSessionModel
from medhub_api.modules.schedule.models.shift_template_model import ShiftTemplateModel
from medhub_api.modules.schedule.models.weekly_schedule_template_model import (
    WeeklyScheduleTemplateModel,
)
from medhub_api.modules.schedule.repositories.clinic_room_repository import ClinicRoomRepository
from medhub_api.modules.schedule.repositories.clinic_session_repository import (
    ClinicSessionRepository,
)
from medhub_api.modules.schedule.repositories.shift_template_repository import (
    ShiftTemplateRepository,
)
from medhub_api.modules.schedule.repositories.weekly_schedule_template_repository import (
    WeeklyScheduleTemplateRepository,
)
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    build_taipei_timestamps,
    build_weekly_template_dto,
    compute_shift_overlap_groups,
    normalize_schedule_name,
    time_ranges_overlap,
    to_clinic_session_dto,
    to_room_dto,
    to_shift_template_dto,
    validate_time_range,
)
from medhub_api.modules.staff.dto.staff_dto import (
    SchedulablePractitionerDto,
    StaffPractitionerStatusDto,
)
from medhub_api.modules.staff.services.queries.staff_query_service import StaffQueryService


def _is_pg_constraint_violation(exc: IntegrityError, constraint_name: str, sqlstate: str) -> bool:
    orig = exc.orig
    orig_sqlstate = getattr(orig, "sqlstate", None)
    text_msg = str(orig) if orig is not None else str(exc)
    return orig_sqlstate == sqlstate or constraint_name in text_msg


def _room_audit_snapshot(room: ClinicRoomModel) -> dict[str, object]:
    return {
        "name": room.name,
        "roomCode": room.room_code,
        "description": room.description,
        "sortOrder": room.sort_order,
        "isActive": room.is_active,
    }


def _shift_audit_snapshot(shift: ShiftTemplateModel) -> dict[str, object]:
    return {
        "code": shift.code,
        "name": shift.name,
        "startTime": format_hhmm(shift.start_time),
        "endTime": format_hhmm(shift.end_time),
        "overlapPriority": shift.overlap_priority,
        "sortOrder": shift.sort_order,
        "isActive": shift.is_active,
    }


def _weekly_template_audit_snapshot(template: WeeklyScheduleTemplateModel) -> dict[str, object]:
    return {
        "dayOfWeek": template.day_of_week,
        "shiftTemplateId": str(template.shift_template_id),
        "roomId": str(template.room_id),
        "practitionerId": str(template.practitioner_id),
        "defaultMaxQuota": template.default_max_quota,
        "notes": template.notes,
        "isActive": template.is_active,
    }


def _session_audit_snapshot(clinic_session: ClinicSessionModel) -> dict[str, object]:
    return {
        "sessionDate": clinic_session.session_date.isoformat(),
        "roomId": str(clinic_session.room_id),
        "roomNameSnapshot": clinic_session.room_name_snapshot,
        "shiftNameSnapshot": clinic_session.shift_name_snapshot,
        "startTime": format_hhmm(clinic_session.start_time),
        "endTime": format_hhmm(clinic_session.end_time),
        "practitionerId": str(clinic_session.practitioner_id),
        "practitionerNameSnapshot": clinic_session.practitioner_name_snapshot,
        "practitionerRoleSnapshot": clinic_session.practitioner_role_snapshot,
        "maxQuota": clinic_session.max_quota,
        "status": clinic_session.status,
        "notes": clinic_session.notes,
        "suspendReason": clinic_session.suspend_reason,
    }


def _assert_session_open(clinic_session: ClinicSessionModel) -> None:
    """防衛非 OPEN 診次禁止編輯、代診或重複停診（對齊 02_02/D-07、02_03/D-03）。"""
    if clinic_session.status == SessionStatus.SUSPENDING.value:
        raise BusinessException(
            code=ErrorCode.SCHEDULE_SESSION_SUSPENDING,
            message_key="errors.schedule.sessionSuspending",
            status_code=409,
        )
    if clinic_session.status == SessionStatus.SUSPENDED.value:
        raise BusinessException(
            code=ErrorCode.SCHEDULE_SESSION_SUSPENDED,
            message_key="errors.schedule.sessionSuspended",
            status_code=409,
        )
    if clinic_session.status == SessionStatus.CLOSED_FOR_NEW.value:
        raise BusinessException(
            code=ErrorCode.SCHEDULE_SESSION_CLOSED,
            message_key="errors.schedule.sessionClosed",
            status_code=409,
        )


def _find_overlap_priority_conflicts(
    active_shifts: list[ShiftTemplateModel],
) -> list[dict[str, object]]:
    """檢查任兩啟用中且半開區間直接交錯之班別是否存在重複的 overlap_priority（對齊 02_02/D-03）。"""
    conflicts: list[dict[str, object]] = []
    for idx, left in enumerate(active_shifts):
        for right in active_shifts[idx + 1 :]:
            if (
                time_ranges_overlap(
                    left.start_time,
                    left.end_time,
                    right.start_time,
                    right.end_time,
                )
                and left.overlap_priority == right.overlap_priority
            ):
                conflicts.append(
                    {
                        "overlapPriority": left.overlap_priority,
                        "shiftNames": [left.name, right.name],
                    }
                )
    return conflicts


class ScheduleCommandService:
    """排班模組核心寫入服務（僅限本 Boundary 內部 CommandUseCase 呼叫，對齊 02_02/D-01～D-10）。"""

    def __init__(
        self,
        room_repository: ClinicRoomRepository,
        shift_template_repository: ShiftTemplateRepository,
        weekly_template_repository: WeeklyScheduleTemplateRepository,
        session_repository: ClinicSessionRepository,
        staff_query_service: StaffQueryService,
    ) -> None:
        self._room_repository = room_repository
        self._shift_template_repository = shift_template_repository
        self._weekly_template_repository = weekly_template_repository
        self._session_repository = session_repository
        self._staff_query_service = staff_query_service

    # -----------------------------------------------------------------------
    # 群組 1：診間維護（軟停用禁硬刪）
    # -----------------------------------------------------------------------

    async def create_room(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        payload: CreateRoomRequestDto,
    ) -> tuple[ClinicRoomDto, dict[str, object]]:
        clean_name = payload.name.strip()
        normalized = normalize_schedule_name(clean_name)
        existing = await self._room_repository.find_active_by_normalized_name(
            session, clinic_id=clinic_id, normalized_name=normalized
        )
        if existing is not None:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_ROOM_NAME_DUPLICATE,
                message_key="errors.schedule.roomNameDuplicate",
                status_code=409,
            )
        try:
            room = await self._room_repository.create(
                session,
                clinic_id=clinic_id,
                name=clean_name,
                room_code=payload.room_code.strip() if payload.room_code else None,
                description=payload.description.strip() if payload.description else None,
                sort_order=payload.sort_order,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(exc, "uq_clinic_rooms_clinic_active_name", "23505"):
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_ROOM_NAME_DUPLICATE,
                    message_key="errors.schedule.roomNameDuplicate",
                    status_code=409,
                ) from exc
            raise
        return to_room_dto(room), _room_audit_snapshot(room)

    async def update_room(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_id: UUID,
        payload: UpdateRoomRequestDto,
    ) -> tuple[ClinicRoomDto, dict[str, object], dict[str, object]]:
        room = await self._room_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, room_id=room_id
        )
        if room is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        before_data = _room_audit_snapshot(room)

        new_name = (
            payload.name.strip()
            if "name" in payload.model_fields_set and payload.name is not None
            else room.name
        )
        new_room_code = (
            (payload.room_code.strip() if payload.room_code else None)
            if "room_code" in payload.model_fields_set
            else room.room_code
        )
        new_description = (
            (payload.description.strip() if payload.description else None)
            if "description" in payload.model_fields_set
            else room.description
        )
        new_sort_order = (
            payload.sort_order
            if "sort_order" in payload.model_fields_set and payload.sort_order is not None
            else room.sort_order
        )
        new_is_active = (
            payload.is_active
            if "is_active" in payload.model_fields_set and payload.is_active is not None
            else room.is_active
        )

        if new_is_active:
            conflict = await self._room_repository.find_active_by_normalized_name(
                session,
                clinic_id=clinic_id,
                normalized_name=normalize_schedule_name(new_name),
                exclude_room_id=room.id,
            )
            if conflict is not None:
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_ROOM_NAME_DUPLICATE,
                    message_key="errors.schedule.roomNameDuplicate",
                    status_code=409,
                )

        try:
            updated = await self._room_repository.update(
                session,
                room=room,
                name=new_name,
                room_code=new_room_code,
                description=new_description,
                sort_order=new_sort_order,
                is_active=new_is_active,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(exc, "uq_clinic_rooms_clinic_active_name", "23505"):
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_ROOM_NAME_DUPLICATE,
                    message_key="errors.schedule.roomNameDuplicate",
                    status_code=409,
                ) from exc
            raise
        return to_room_dto(updated), before_data, _room_audit_snapshot(updated)

    # -----------------------------------------------------------------------
    # 群組 2：動態班別時段與交錯派單優先序（絕不修改歷史診次 E11）
    # -----------------------------------------------------------------------

    async def ensure_default_shift_templates(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> list[ShiftTemplateModel]:
        return await self._shift_template_repository.ensure_defaults_for_clinic(
            session, clinic_id=clinic_id
        )

    async def create_shift_template(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        payload: CreateShiftTemplateRequestDto,
    ) -> tuple[ShiftTemplateMutationResponseDto, dict[str, object]]:
        clean_name = payload.name.strip()
        normalized = normalize_schedule_name(clean_name)
        existing = await self._shift_template_repository.find_active_by_normalized_name(
            session, clinic_id=clinic_id, normalized_name=normalized
        )
        if existing is not None:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_SHIFT_NAME_DUPLICATE,
                message_key="errors.schedule.shiftNameDuplicate",
                status_code=409,
            )

        active_shifts = await self._shift_template_repository.list_by_clinic(
            session, clinic_id=clinic_id, include_inactive=False
        )
        overlapping_others = [
            other
            for other in active_shifts
            if time_ranges_overlap(
                payload.start_time, payload.end_time, other.start_time, other.end_time
            )
        ]

        if payload.overlap_priority is None:
            # 與既有班別交錯時預設後面交接班別優先序較高（max + 1）；無交錯則預設 1（對齊 02_02/D-03）
            resolved_priority = (
                max((other.overlap_priority for other in overlapping_others), default=0) + 1
                if overlapping_others
                else 1
            )
        else:
            resolved_priority = payload.overlap_priority

        try:
            created = await self._shift_template_repository.create(
                session,
                clinic_id=clinic_id,
                name=clean_name,
                start_time=payload.start_time,
                end_time=payload.end_time,
                overlap_priority=resolved_priority,
                sort_order=payload.sort_order,
                code=None,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(exc, "uq_shift_templates_clinic_active_name", "23505"):
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_SHIFT_NAME_DUPLICATE,
                    message_key="errors.schedule.shiftNameDuplicate",
                    status_code=409,
                ) from exc
            raise

        all_active = [*active_shifts, created]
        conflicts = _find_overlap_priority_conflicts(all_active)
        if conflicts:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_SHIFT_OVERLAP_PRIORITY_CONFLICT,
                message_key="errors.schedule.shiftOverlapPriorityConflict",
                status_code=409,
                details={"conflicts": conflicts},
            )

        overlap_groups = compute_shift_overlap_groups(all_active)
        return (
            ShiftTemplateMutationResponseDto(
                item=to_shift_template_dto(created),
                has_overlaps=len(overlap_groups) > 0,
                overlap_groups=overlap_groups,
            ),
            _shift_audit_snapshot(created),
        )

    async def update_shift_template(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        shift_template_id: UUID,
        payload: UpdateShiftTemplateRequestDto,
    ) -> tuple[ShiftTemplateMutationResponseDto, dict[str, object], dict[str, object]]:
        shift = await self._shift_template_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, shift_template_id=shift_template_id
        )
        if shift is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        before_data = _shift_audit_snapshot(shift)

        new_name = (
            payload.name.strip()
            if "name" in payload.model_fields_set and payload.name is not None
            else shift.name
        )
        new_start = (
            payload.start_time
            if "start_time" in payload.model_fields_set and payload.start_time is not None
            else shift.start_time
        )
        new_end = (
            payload.end_time
            if "end_time" in payload.model_fields_set and payload.end_time is not None
            else shift.end_time
        )
        new_priority = (
            payload.overlap_priority
            if "overlap_priority" in payload.model_fields_set
            and payload.overlap_priority is not None
            else shift.overlap_priority
        )
        new_sort_order = (
            payload.sort_order
            if "sort_order" in payload.model_fields_set and payload.sort_order is not None
            else shift.sort_order
        )
        new_is_active = (
            payload.is_active
            if "is_active" in payload.model_fields_set and payload.is_active is not None
            else shift.is_active
        )

        validate_time_range(new_start, new_end)

        if new_is_active:
            name_conflict = await self._shift_template_repository.find_active_by_normalized_name(
                session,
                clinic_id=clinic_id,
                normalized_name=normalize_schedule_name(new_name),
                exclude_shift_id=shift.id,
            )
            if name_conflict is not None:
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_SHIFT_NAME_DUPLICATE,
                    message_key="errors.schedule.shiftNameDuplicate",
                    status_code=409,
                )

        # 僅更新 shift_templates 本身，嚴禁更動任何既有 clinic_sessions 快照（守死 E11 TC-027）
        try:
            updated = await self._shift_template_repository.update(
                session,
                shift=shift,
                name=new_name,
                start_time=new_start,
                end_time=new_end,
                overlap_priority=new_priority,
                sort_order=new_sort_order,
                is_active=new_is_active,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(exc, "uq_shift_templates_clinic_active_name", "23505"):
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_SHIFT_NAME_DUPLICATE,
                    message_key="errors.schedule.shiftNameDuplicate",
                    status_code=409,
                ) from exc
            raise

        all_active = await self._shift_template_repository.list_by_clinic(
            session, clinic_id=clinic_id, include_inactive=False
        )
        conflicts = _find_overlap_priority_conflicts(all_active)
        if conflicts:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_SHIFT_OVERLAP_PRIORITY_CONFLICT,
                message_key="errors.schedule.shiftOverlapPriorityConflict",
                status_code=409,
                details={"conflicts": conflicts},
            )

        overlap_groups = compute_shift_overlap_groups(all_active)
        return (
            ShiftTemplateMutationResponseDto(
                item=to_shift_template_dto(updated),
                has_overlaps=len(overlap_groups) > 0,
                overlap_groups=overlap_groups,
            ),
            before_data,
            _shift_audit_snapshot(updated),
        )

    async def update_overlap_priorities(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        payload: UpdateShiftOverlapPrioritiesRequestDto,
    ) -> tuple[ShiftTemplateListResponseDto, dict[str, object], dict[str, object]]:
        all_shifts = await self._shift_template_repository.list_by_clinic(
            session, clinic_id=clinic_id, include_inactive=True
        )
        by_id = {shift.id: shift for shift in all_shifts}

        before_map: dict[str, int] = {}
        after_map: dict[str, int] = {}
        updates: list[tuple[ShiftTemplateModel, int]] = []
        seen_ids: set[UUID] = set()

        for item in payload.items:
            if item.shift_template_id in seen_ids:
                continue
            seen_ids.add(item.shift_template_id)
            target = by_id.get(item.shift_template_id)
            if target is None:
                raise BusinessException(
                    code=ErrorCode.RESOURCE_NOT_FOUND,
                    message_key="errors.common.notFound",
                    status_code=404,
                )
            before_map[str(target.id)] = target.overlap_priority
            after_map[str(target.id)] = item.overlap_priority
            updates.append((target, item.overlap_priority))

        await self._shift_template_repository.update_overlap_priorities(session, updates=updates)

        active_shifts = [shift for shift in all_shifts if shift.is_active]
        conflicts = _find_overlap_priority_conflicts(active_shifts)
        if conflicts:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_SHIFT_OVERLAP_PRIORITY_CONFLICT,
                message_key="errors.schedule.shiftOverlapPriorityConflict",
                status_code=409,
                details={"conflicts": conflicts},
            )

        overlap_groups = compute_shift_overlap_groups(active_shifts)
        return (
            ShiftTemplateListResponseDto(
                items=[to_shift_template_dto(shift) for shift in all_shifts],
                has_overlaps=len(overlap_groups) > 0,
                overlap_groups=overlap_groups,
            ),
            {"overlapPriorities": before_map},
            {"overlapPriorities": after_map},
        )

    # -----------------------------------------------------------------------
    # 群組 3：每週固定門診範本與一鍵冪等套用
    # -----------------------------------------------------------------------

    async def _require_active_room(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        room_id: UUID,
    ) -> ClinicRoomModel:
        room = await self._room_repository.get_by_id(session, clinic_id=clinic_id, room_id=room_id)
        if room is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        if not room.is_active:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_ROOM_INACTIVE,
                message_key="errors.schedule.roomInactive",
                status_code=400,
            )
        return room

    async def _require_active_shift(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        shift_template_id: UUID,
    ) -> ShiftTemplateModel:
        shift = await self._shift_template_repository.get_by_id(
            session, clinic_id=clinic_id, shift_template_id=shift_template_id
        )
        if shift is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        if not shift.is_active:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_SHIFT_INACTIVE,
                message_key="errors.schedule.shiftInactive",
                status_code=400,
            )
        return shift

    async def _require_eligible_practitioner(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        practitioner_id: UUID,
    ) -> SchedulablePractitionerDto:
        practitioner = await self._staff_query_service.get_schedulable_practitioner(
            clinic_id=clinic_id,
            user_id=practitioner_id,
            session=session,
        )
        if practitioner is None:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_PRACTITIONER_NOT_ELIGIBLE,
                message_key="errors.schedule.practitionerNotEligible",
                status_code=400,
            )
        return practitioner

    async def _find_weekly_practitioner_overlaps(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        day_of_week: int,
        shift: ShiftTemplateModel,
        practitioner: SchedulablePractitionerDto,
        exclude_template_id: UUID | None = None,
    ) -> list[PractitionerOverlapWarningDto]:
        """查詢同星期重疊時段該主診人員於他房之啟用週表規則（僅軟提示、絕不阻擋，對齊 02_02/D-05）。"""
        active_templates = await self._weekly_template_repository.list_by_clinic(
            session, clinic_id=clinic_id, only_active=True
        )
        same_day_same_prac = [
            tpl
            for tpl in active_templates
            if tpl.day_of_week == day_of_week
            and tpl.practitioner_id == practitioner.id
            and (exclude_template_id is None or tpl.id != exclude_template_id)
        ]
        if not same_day_same_prac:
            return []

        other_shift_ids = list({tpl.shift_template_id for tpl in same_day_same_prac})
        other_room_ids = list({tpl.room_id for tpl in same_day_same_prac})
        shifts_map = await self._shift_template_repository.list_by_ids(
            session, clinic_id=clinic_id, shift_template_ids=other_shift_ids
        )
        rooms_map = await self._room_repository.list_by_ids(
            session, clinic_id=clinic_id, room_ids=other_room_ids
        )

        warnings: list[PractitionerOverlapWarningDto] = []
        for tpl in same_day_same_prac:
            other_shift = shifts_map.get(tpl.shift_template_id)
            other_room = rooms_map.get(tpl.room_id)
            if other_shift is None or not other_shift.is_active:
                continue
            if other_room is None or not other_room.is_active:
                continue
            if time_ranges_overlap(
                shift.start_time, shift.end_time, other_shift.start_time, other_shift.end_time
            ):
                warnings.append(
                    PractitionerOverlapWarningDto(
                        practitioner_id=practitioner.id,
                        practitioner_name=practitioner.display_name,
                        day_of_week=day_of_week,
                        conflicting_room_name=other_room.name,
                        conflicting_shift_name=other_shift.name,
                        conflicting_start_time=format_hhmm(other_shift.start_time),
                        conflicting_end_time=format_hhmm(other_shift.end_time),
                        conflicting_id=tpl.id,
                    )
                )
        return warnings

    async def create_weekly_template(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        payload: CreateWeeklyTemplateRequestDto,
    ) -> tuple[WeeklyScheduleTemplateMutationResponseDto, dict[str, object]]:
        room = await self._require_active_room(
            session, clinic_id=clinic_id, room_id=payload.room_id
        )
        shift = await self._require_active_shift(
            session, clinic_id=clinic_id, shift_template_id=payload.shift_template_id
        )
        practitioner = await self._require_eligible_practitioner(
            session, clinic_id=clinic_id, practitioner_id=payload.practitioner_id
        )

        duplicate = await self._weekly_template_repository.find_active_duplicate(
            session,
            clinic_id=clinic_id,
            day_of_week=payload.day_of_week,
            shift_template_id=shift.id,
            room_id=room.id,
        )
        if duplicate is not None:
            raise BusinessException(
                code=ErrorCode.SCHEDULE_WEEKLY_TEMPLATE_DUPLICATE,
                message_key="errors.schedule.weeklyTemplateDuplicate",
                status_code=409,
            )

        warnings = await self._find_weekly_practitioner_overlaps(
            session,
            clinic_id=clinic_id,
            day_of_week=payload.day_of_week,
            shift=shift,
            practitioner=practitioner,
        )

        try:
            created = await self._weekly_template_repository.create(
                session,
                clinic_id=clinic_id,
                day_of_week=payload.day_of_week,
                shift_template_id=shift.id,
                room_id=room.id,
                practitioner_id=practitioner.id,
                default_max_quota=payload.default_max_quota,
                notes=payload.notes.strip() if payload.notes else None,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(
                exc, "uq_weekly_templates_clinic_day_shift_room_active", "23505"
            ):
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_WEEKLY_TEMPLATE_DUPLICATE,
                    message_key="errors.schedule.weeklyTemplateDuplicate",
                    status_code=409,
                ) from exc
            raise

        practitioner_status = StaffPractitionerStatusDto(
            id=practitioner.id,
            display_name=practitioner.display_name,
            is_active=True,
            is_eligible=True,
            primary_role=practitioner.primary_role,
            roles=practitioner.roles,
            job_title=practitioner.job_title,
        )
        dto = build_weekly_template_dto(
            template=created,
            room=room,
            shift=shift,
            practitioner_status=practitioner_status,
        )
        return (
            WeeklyScheduleTemplateMutationResponseDto(
                item=dto,
                practitioner_overlap_warnings=warnings,
            ),
            _weekly_template_audit_snapshot(created),
        )

    async def update_weekly_template(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        template_id: UUID,
        payload: UpdateWeeklyTemplateRequestDto,
    ) -> tuple[WeeklyScheduleTemplateMutationResponseDto, dict[str, object], dict[str, object]]:
        template = await self._weekly_template_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, template_id=template_id
        )
        if template is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        before_data = _weekly_template_audit_snapshot(template)

        new_day = (
            payload.day_of_week
            if "day_of_week" in payload.model_fields_set and payload.day_of_week is not None
            else template.day_of_week
        )
        new_shift_id = (
            payload.shift_template_id
            if "shift_template_id" in payload.model_fields_set
            and payload.shift_template_id is not None
            else template.shift_template_id
        )
        new_room_id = (
            payload.room_id
            if "room_id" in payload.model_fields_set and payload.room_id is not None
            else template.room_id
        )
        new_practitioner_id = (
            payload.practitioner_id
            if "practitioner_id" in payload.model_fields_set and payload.practitioner_id is not None
            else template.practitioner_id
        )
        new_default_max_quota = (
            payload.default_max_quota
            if "default_max_quota" in payload.model_fields_set
            else template.default_max_quota
        )
        new_notes = (
            (payload.notes.strip() if payload.notes else None)
            if "notes" in payload.model_fields_set
            else template.notes
        )
        new_is_active = (
            payload.is_active
            if "is_active" in payload.model_fields_set and payload.is_active is not None
            else template.is_active
        )

        warnings: list[PractitionerOverlapWarningDto] = []
        if new_is_active:
            room = await self._require_active_room(
                session, clinic_id=clinic_id, room_id=new_room_id
            )
            shift = await self._require_active_shift(
                session, clinic_id=clinic_id, shift_template_id=new_shift_id
            )
            practitioner = await self._require_eligible_practitioner(
                session, clinic_id=clinic_id, practitioner_id=new_practitioner_id
            )
            duplicate = await self._weekly_template_repository.find_active_duplicate(
                session,
                clinic_id=clinic_id,
                day_of_week=new_day,
                shift_template_id=shift.id,
                room_id=room.id,
                exclude_template_id=template.id,
            )
            if duplicate is not None:
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_WEEKLY_TEMPLATE_DUPLICATE,
                    message_key="errors.schedule.weeklyTemplateDuplicate",
                    status_code=409,
                )
            warnings = await self._find_weekly_practitioner_overlaps(
                session,
                clinic_id=clinic_id,
                day_of_week=new_day,
                shift=shift,
                practitioner=practitioner,
                exclude_template_id=template.id,
            )
            practitioner_status: StaffPractitionerStatusDto | None = StaffPractitionerStatusDto(
                id=practitioner.id,
                display_name=practitioner.display_name,
                is_active=True,
                is_eligible=True,
                primary_role=practitioner.primary_role,
                roles=practitioner.roles,
                job_title=practitioner.job_title,
            )
        else:
            room_opt = await self._room_repository.get_by_id(
                session, clinic_id=clinic_id, room_id=new_room_id
            )
            shift_opt = await self._shift_template_repository.get_by_id(
                session, clinic_id=clinic_id, shift_template_id=new_shift_id
            )
            if room_opt is None or shift_opt is None:
                raise BusinessException(
                    code=ErrorCode.RESOURCE_NOT_FOUND,
                    message_key="errors.common.notFound",
                    status_code=404,
                )
            room = room_opt
            shift = shift_opt
            status_map = await self._staff_query_service.list_practitioner_statuses_by_ids(
                clinic_id=clinic_id,
                user_ids=[new_practitioner_id],
                session=session,
            )
            practitioner_status = status_map.get(new_practitioner_id)

        try:
            updated = await self._weekly_template_repository.update(
                session,
                template=template,
                day_of_week=new_day,
                shift_template_id=shift.id,
                room_id=room.id,
                practitioner_id=new_practitioner_id,
                default_max_quota=new_default_max_quota,
                notes=new_notes,
                is_active=new_is_active,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(
                exc, "uq_weekly_templates_clinic_day_shift_room_active", "23505"
            ):
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_WEEKLY_TEMPLATE_DUPLICATE,
                    message_key="errors.schedule.weeklyTemplateDuplicate",
                    status_code=409,
                ) from exc
            raise

        dto = build_weekly_template_dto(
            template=updated,
            room=room,
            shift=shift,
            practitioner_status=practitioner_status,
        )
        return (
            WeeklyScheduleTemplateMutationResponseDto(
                item=dto,
                practitioner_overlap_warnings=warnings,
            ),
            before_data,
            _weekly_template_audit_snapshot(updated),
        )

    async def delete_weekly_template(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        template_id: UUID,
    ) -> dict[str, object]:
        template = await self._weekly_template_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, template_id=template_id
        )
        if template is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        before_data = _weekly_template_audit_snapshot(template)
        await self._weekly_template_repository.delete(session, template=template)
        return before_data

    async def apply_weekly_templates(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        start_date: date,
        end_date: date,
    ) -> tuple[ApplyWeeklyTemplatesResponseDto, dict[str, object]]:
        """逐日冪等套用啟用中之每週門診範本（於呼叫端診所排他鎖下執行，對齊 02_02/D-06、TC-029）。"""
        active_templates = await self._weekly_template_repository.list_by_clinic(
            session, clinic_id=clinic_id, only_active=True
        )
        room_ids = list({tpl.room_id for tpl in active_templates})
        shift_ids = list({tpl.shift_template_id for tpl in active_templates})
        prac_ids = list({tpl.practitioner_id for tpl in active_templates})

        rooms_map = await self._room_repository.list_by_ids(
            session, clinic_id=clinic_id, room_ids=room_ids
        )
        shifts_map = await self._shift_template_repository.list_by_ids(
            session, clinic_id=clinic_id, shift_template_ids=shift_ids
        )
        practitioner_statuses = await self._staff_query_service.list_practitioner_statuses_by_ids(
            clinic_id=clinic_id, user_ids=prac_ids, session=session
        )

        # 按 ISO 星期 1..7 預分組並依班別開始時間與診間排序穩定排列
        by_day: dict[int, list[WeeklyScheduleTemplateModel]] = {}
        for tpl in active_templates:
            by_day.setdefault(tpl.day_of_week, []).append(tpl)
        for day_items in by_day.values():
            day_items.sort(
                key=lambda item: (
                    shifts_map[item.shift_template_id].start_time
                    if item.shift_template_id in shifts_map
                    else item.created_at.time(),
                    rooms_map[item.room_id].sort_order if item.room_id in rooms_map else 9999,
                    item.created_at,
                )
            )

        existing_sessions = await self._session_repository.list_by_clinic_and_range(
            session,
            clinic_id=clinic_id,
            start_date=start_date,
            end_date=end_date,
            exclude_suspended=True,
        )
        # 記憶體重疊池：保留當區間全部非停診診次，每建立 1 筆即時加入防同輪規則互相重疊
        active_pool: list[ClinicSessionModel] = list(existing_sessions)

        created_dtos: list[ClinicSessionDto] = []
        skipped_items: list[SkippedWeeklyTemplateItemDto] = []
        warnings: list[PractitionerOverlapWarningDto] = []
        skipped_overlap_count = 0
        skipped_inactive_count = 0

        cursor_date = start_date
        while cursor_date <= end_date:
            iso_day = cursor_date.isoweekday()
            for tpl in by_day.get(iso_day, []):
                room = rooms_map.get(tpl.room_id)
                shift = shifts_map.get(tpl.shift_template_id)
                prac_status = practitioner_statuses.get(tpl.practitioner_id)

                room_name = room.name if room is not None else "—"
                shift_name = shift.name if shift is not None else "—"
                prac_name = prac_status.display_name if prac_status is not None else "—"

                if room is None or not room.is_active:
                    skipped_inactive_count += 1
                    skipped_items.append(
                        SkippedWeeklyTemplateItemDto(
                            session_date=cursor_date,
                            day_of_week=iso_day,
                            weekly_template_id=tpl.id,
                            room_name=room_name,
                            shift_name=shift_name,
                            practitioner_name=prac_name,
                            reason=WeeklyTemplateApplySkipReason.INACTIVE_ROOM,
                        )
                    )
                    continue
                if shift is None or not shift.is_active:
                    skipped_inactive_count += 1
                    skipped_items.append(
                        SkippedWeeklyTemplateItemDto(
                            session_date=cursor_date,
                            day_of_week=iso_day,
                            weekly_template_id=tpl.id,
                            room_name=room_name,
                            shift_name=shift_name,
                            practitioner_name=prac_name,
                            reason=WeeklyTemplateApplySkipReason.INACTIVE_SHIFT,
                        )
                    )
                    continue
                if prac_status is None or not prac_status.is_eligible:
                    skipped_inactive_count += 1
                    skipped_items.append(
                        SkippedWeeklyTemplateItemDto(
                            session_date=cursor_date,
                            day_of_week=iso_day,
                            weekly_template_id=tpl.id,
                            room_name=room_name,
                            shift_name=shift_name,
                            practitioner_name=prac_name,
                            reason=WeeklyTemplateApplySkipReason.INELIGIBLE_PRACTITIONER,
                        )
                    )
                    continue

                starts_at, ends_at = build_taipei_timestamps(
                    cursor_date, shift.start_time, shift.end_time
                )

                has_room_overlap = any(
                    existing.room_id == room.id
                    and existing.starts_at < ends_at
                    and existing.ends_at > starts_at
                    for existing in active_pool
                )
                if has_room_overlap:
                    skipped_overlap_count += 1
                    skipped_items.append(
                        SkippedWeeklyTemplateItemDto(
                            session_date=cursor_date,
                            day_of_week=iso_day,
                            weekly_template_id=tpl.id,
                            room_name=room_name,
                            shift_name=shift_name,
                            practitioner_name=prac_name,
                            reason=WeeklyTemplateApplySkipReason.OVERLAP,
                        )
                    )
                    continue

                # 同主診人員同時段他房重疊僅蒐集軟提示、絕不阻擋（對齊 02_02/D-05）
                for existing in active_pool:
                    if (
                        existing.practitioner_id == prac_status.id
                        and existing.starts_at < ends_at
                        and existing.ends_at > starts_at
                    ):
                        warnings.append(
                            PractitionerOverlapWarningDto(
                                practitioner_id=prac_status.id,
                                practitioner_name=prac_status.display_name,
                                target_date=cursor_date,
                                conflicting_room_name=existing.room_name_snapshot,
                                conflicting_shift_name=existing.shift_name_snapshot,
                                conflicting_start_time=format_hhmm(existing.start_time),
                                conflicting_end_time=format_hhmm(existing.end_time),
                                conflicting_id=existing.id,
                            )
                        )

                created_model = await self._session_repository.create(
                    session,
                    clinic_id=clinic_id,
                    session_date=cursor_date,
                    room_id=room.id,
                    room_name_snapshot=room.name,
                    shift_template_id=shift.id,
                    shift_name_snapshot=shift.name,
                    start_time=shift.start_time,
                    end_time=shift.end_time,
                    starts_at=starts_at,
                    ends_at=ends_at,
                    practitioner_id=prac_status.id,
                    practitioner_name_snapshot=prac_status.display_name,
                    practitioner_role_snapshot=prac_status.primary_role.value,
                    max_quota=tpl.default_max_quota,
                    source_weekly_template_id=tpl.id,
                    notes=tpl.notes,
                )
                active_pool.append(created_model)
                created_dtos.append(to_clinic_session_dto(created_model))

            cursor_date += timedelta(days=1)

        response = ApplyWeeklyTemplatesResponseDto(
            start_date=start_date,
            end_date=end_date,
            created_count=len(created_dtos),
            skipped_overlap_count=skipped_overlap_count,
            skipped_inactive_count=skipped_inactive_count,
            created_sessions=created_dtos,
            skipped_items=skipped_items,
            practitioner_overlap_warnings=warnings,
        )
        audit_summary: dict[str, object] = {
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "createdCount": len(created_dtos),
            "skippedOverlapCount": skipped_overlap_count,
            "skippedInactiveCount": skipped_inactive_count,
        }
        return response, audit_summary

    # -----------------------------------------------------------------------
    # 群組 4：門診診次管理、整診代診與停診骨架
    # -----------------------------------------------------------------------

    async def create_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        payload: CreateSessionRequestDto,
    ) -> tuple[ClinicSessionMutationResponseDto, dict[str, object]]:
        # 1. 決定來源班別與時間區間（選用模板或臨時自訂時段，對齊 02_02/D-09、D-10）
        shift_template_id: UUID | None = None
        if payload.shift_template_id is not None:
            shift = await self._require_active_shift(
                session, clinic_id=clinic_id, shift_template_id=payload.shift_template_id
            )
            shift_template_id = shift.id
            resolved_shift_name = payload.shift_name.strip() if payload.shift_name else shift.name
            resolved_start = payload.start_time or shift.start_time
            resolved_end = payload.end_time or shift.end_time
        else:
            if (
                not payload.shift_name
                or not payload.shift_name.strip()
                or payload.start_time is None
                or payload.end_time is None
            ):
                raise BusinessException(
                    code=ErrorCode.VALIDATION_ERROR,
                    message_key="errors.common.validationFailed",
                    status_code=400,
                )
            resolved_shift_name = payload.shift_name.strip()
            resolved_start = payload.start_time
            resolved_end = payload.end_time

        validate_time_range(resolved_start, resolved_end)
        starts_at, ends_at = build_taipei_timestamps(
            payload.session_date, resolved_start, resolved_end
        )

        # 2. 驗證目標診間啟用中與主診人員具 ENCOUNTER_WRITE 資格（對齊 02_02/D-04、D-10）
        room = await self._require_active_room(
            session, clinic_id=clinic_id, room_id=payload.room_id
        )
        practitioner = await self._require_eligible_practitioner(
            session, clinic_id=clinic_id, practitioner_id=payload.practitioner_id
        )

        # 3. 預檢同診間非停診重疊診次（硬阻擋 409，並由 DB PG16 EXCLUDE USING gist 兜底併發）
        room_conflicts = await self._session_repository.find_overlapping_in_room(
            session,
            clinic_id=clinic_id,
            room_id=room.id,
            starts_at=starts_at,
            ends_at=ends_at,
        )
        if room_conflicts:
            first = room_conflicts[0]
            raise BusinessException(
                code=ErrorCode.SCHEDULE_ROOM_TIME_CONFLICT,
                message_key="errors.schedule.roomTimeConflict",
                status_code=409,
                details={
                    "conflictingSessionId": str(first.id),
                    "roomName": first.room_name_snapshot,
                    "shiftName": first.shift_name_snapshot,
                    "startTime": format_hhmm(first.start_time),
                    "endTime": format_hhmm(first.end_time),
                },
            )

        # 4. 查詢同主診人員同時段其他診間診次組裝軟提示（絕不阻擋，對齊 02_02/D-05）
        prac_overlaps = await self._session_repository.find_overlapping_for_practitioner(
            session,
            clinic_id=clinic_id,
            practitioner_id=practitioner.id,
            starts_at=starts_at,
            ends_at=ends_at,
        )
        warnings = [
            PractitionerOverlapWarningDto(
                practitioner_id=practitioner.id,
                practitioner_name=practitioner.display_name,
                target_date=payload.session_date,
                conflicting_room_name=other.room_name_snapshot,
                conflicting_shift_name=other.shift_name_snapshot,
                conflicting_start_time=format_hhmm(other.start_time),
                conflicting_end_time=format_hhmm(other.end_time),
                conflicting_id=other.id,
            )
            for other in prac_overlaps
        ]

        # 5. 寫入診次快照（捕捉高併發 PG16 ExclusionViolation 23P01 轉回 409）
        try:
            created = await self._session_repository.create(
                session,
                clinic_id=clinic_id,
                session_date=payload.session_date,
                room_id=room.id,
                room_name_snapshot=room.name,
                shift_template_id=shift_template_id,
                shift_name_snapshot=resolved_shift_name,
                start_time=resolved_start,
                end_time=resolved_end,
                starts_at=starts_at,
                ends_at=ends_at,
                practitioner_id=practitioner.id,
                practitioner_name_snapshot=practitioner.display_name,
                practitioner_role_snapshot=practitioner.primary_role.value,
                max_quota=payload.max_quota,
                source_weekly_template_id=None,
                notes=payload.notes.strip() if payload.notes else None,
            )
        except IntegrityError as exc:
            if _is_pg_constraint_violation(exc, "ex_clinic_sessions_room_time_no_overlap", "23P01"):
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_ROOM_TIME_CONFLICT,
                    message_key="errors.schedule.roomTimeConflict",
                    status_code=409,
                ) from exc
            raise

        return (
            ClinicSessionMutationResponseDto(
                item=to_clinic_session_dto(created),
                practitioner_overlap_warnings=warnings,
            ),
            _session_audit_snapshot(created),
        )

    async def update_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        payload: UpdateSessionRequestDto,
    ) -> tuple[ClinicSessionDto, dict[str, object], dict[str, object]]:
        clinic_session = await self._session_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, session_id=session_id
        )
        if clinic_session is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        before_data = _session_audit_snapshot(clinic_session)
        _assert_session_open(clinic_session)

        new_max_quota = (
            payload.max_quota
            if "max_quota" in payload.model_fields_set
            else clinic_session.max_quota
        )
        new_notes = (
            (payload.notes.strip() if payload.notes else None)
            if "notes" in payload.model_fields_set
            else clinic_session.notes
        )

        updated = await self._session_repository.update_quota_and_notes(
            session,
            clinic_session=clinic_session,
            max_quota=new_max_quota,
            notes=new_notes,
        )
        return to_clinic_session_dto(updated), before_data, _session_audit_snapshot(updated)

    async def substitute_practitioner(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        payload: SubstituteSessionPractitionerRequestDto,
    ) -> tuple[ClinicSessionMutationResponseDto, dict[str, object], dict[str, object]]:
        clinic_session = await self._session_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, session_id=session_id
        )
        if clinic_session is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        before_data = _session_audit_snapshot(clinic_session)
        _assert_session_open(clinic_session)

        practitioner = await self._require_eligible_practitioner(
            session, clinic_id=clinic_id, practitioner_id=payload.practitioner_id
        )

        prac_overlaps = await self._session_repository.find_overlapping_for_practitioner(
            session,
            clinic_id=clinic_id,
            practitioner_id=practitioner.id,
            starts_at=clinic_session.starts_at,
            ends_at=clinic_session.ends_at,
            exclude_session_id=clinic_session.id,
        )
        warnings = [
            PractitionerOverlapWarningDto(
                practitioner_id=practitioner.id,
                practitioner_name=practitioner.display_name,
                target_date=clinic_session.session_date,
                conflicting_room_name=other.room_name_snapshot,
                conflicting_shift_name=other.shift_name_snapshot,
                conflicting_start_time=format_hhmm(other.start_time),
                conflicting_end_time=format_hhmm(other.end_time),
                conflicting_id=other.id,
            )
            for other in prac_overlaps
        ]

        # 預留 02_03 同交易掛接未看診掛號連動更換主診人員（TC-030）
        updated = await self._session_repository.substitute_practitioner(
            session,
            clinic_session=clinic_session,
            practitioner_id=practitioner.id,
            practitioner_name_snapshot=practitioner.display_name,
            practitioner_role_snapshot=practitioner.primary_role.value,
        )
        return (
            ClinicSessionMutationResponseDto(
                item=to_clinic_session_dto(updated),
                practitioner_overlap_warnings=warnings,
            ),
            before_data,
            _session_audit_snapshot(updated),
        )

    async def assert_session_open_for_suspend(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> dict[str, object]:
        """FOR UPDATE 鎖定診次並驗證為 OPEN，留存稽核 before_data（對齊 02_03/D-03）。"""
        clinic_session = await self._session_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, session_id=session_id
        )
        if clinic_session is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        _assert_session_open(clinic_session)
        return _session_audit_snapshot(clinic_session)

    async def apply_session_suspension(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        target_status: SessionStatus,
        reason: str | None,
    ) -> tuple[ClinicSessionDto, dict[str, object]]:
        """寫入停診目標狀態（SUSPENDING 或 SUSPENDED）、時間與原因（對齊 02_03/D-03）。"""
        clinic_session = await self._session_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, session_id=session_id
        )
        if clinic_session is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        clean_reason = reason.strip() if reason else None
        updated = await self._session_repository.suspend(
            session,
            clinic_session=clinic_session,
            reason=clean_reason,
            target_status=target_status,
        )
        return to_clinic_session_dto(updated), _session_audit_snapshot(updated)

    async def suspend_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
        payload: SuspendSessionRequestDto,
    ) -> tuple[ClinicSessionDto, dict[str, object], dict[str, object]]:
        """相容輔助方法：驗證 OPEN 並直接轉為 SUSPENDED。"""
        before_data = await self.assert_session_open_for_suspend(
            session, clinic_id=clinic_id, session_id=session_id
        )
        dto, after_data = await self.apply_session_suspension(
            session,
            clinic_id=clinic_id,
            session_id=session_id,
            target_status=SessionStatus.SUSPENDED,
            reason=payload.reason,
        )
        return dto, before_data, after_data

    async def lock_sessions_ordered(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_ids: Sequence[UUID],
    ) -> dict[UUID, ClinicSessionDto]:
        """以固定 UUID 升冪順序 FOR UPDATE 鎖定單筆或雙診次行防交叉改掛死鎖（任一查無拋 404，對齊 02_03/D-07）。"""
        unique_ids = sorted(set(session_ids))
        if not unique_ids:
            return {}
        locked_models = await self._session_repository.list_by_ids_for_update_ordered(
            session,
            clinic_id=clinic_id,
            session_ids=unique_ids,
        )
        if len(locked_models) != len(unique_ids):
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        return {model.id: to_clinic_session_dto(model) for model in locked_models}

    async def allocate_next_sequence(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> int:
        """原子遞增已鎖定診次之 next_sequence_no += 1 並回傳新號序（單調遞增永不回填，對齊 02_03/D-07）。"""
        clinic_session = await self._session_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, session_id=session_id
        )
        if clinic_session is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        return await self._session_repository.increment_sequence_no(
            session, clinic_session=clinic_session
        )

    async def lock_suspending_session_before_data(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> dict[str, object] | None:
        """FOR UPDATE 鎖定診次；僅當狀態為 SUSPENDING 時回傳 before_data，否則冪等返回 None（對齊 02_03/D-03）。"""
        clinic_session = await self._session_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, session_id=session_id
        )
        if clinic_session is None or clinic_session.status != SessionStatus.SUSPENDING.value:
            return None
        return _session_audit_snapshot(clinic_session)

    async def finalize_suspending_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> tuple[ClinicSessionDto, dict[str, object]]:
        """將 SUSPENDING 診次推進為 SUSPENDED 並釋放 PG Partial 排他鎖（對齊 02_03/D-03）。"""
        clinic_session = await self._session_repository.get_by_id_for_update(
            session, clinic_id=clinic_id, session_id=session_id
        )
        if clinic_session is None:
            raise BusinessException(
                code=ErrorCode.RESOURCE_NOT_FOUND,
                message_key="errors.common.notFound",
                status_code=404,
            )
        updated = await self._session_repository.finalize_suspending(
            session, clinic_session=clinic_session
        )
        return to_clinic_session_dto(updated), _session_audit_snapshot(updated)
