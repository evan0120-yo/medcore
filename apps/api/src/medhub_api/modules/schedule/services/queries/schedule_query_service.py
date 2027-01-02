from collections import deque
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, time
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.schedule.dto.schedule_dto import (
    ClinicRoomDto,
    ClinicRoomListResponseDto,
    ClinicSessionDto,
    ClinicSessionListResponseDto,
    ShiftOverlapGroupDto,
    ShiftOverlapMemberDto,
    ShiftTemplateDto,
    ShiftTemplateListResponseDto,
    WeeklyScheduleTemplateDto,
    WeeklyScheduleTemplateListResponseDto,
    format_hhmm,
)
from medhub_api.modules.schedule.enums.schedule_enums import (
    MAX_SCHEDULE_DATE_RANGE_DAYS,
    TAIPEI_TZ,
    SessionStatus,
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
from medhub_api.modules.staff.dto.staff_dto import StaffPractitionerStatusDto


def normalize_schedule_name(raw_name: str) -> str:
    """正規化診間或班別名稱供不區分大小寫與前後空白之唯一性比對。"""
    return raw_name.strip().lower()


def validate_time_range(start_time: time, end_time: time) -> None:
    """驗證當日門診時間區間須滿足 end_time > start_time（對齊 02_02/D-09、TC-032）。"""
    if end_time <= start_time:
        raise BusinessException(
            code=ErrorCode.SCHEDULE_INVALID_TIME_RANGE,
            message_key="errors.schedule.invalidTimeRange",
            status_code=400,
        )


def validate_date_range(start_date: date, end_date: date) -> None:
    """驗證查詢與週表套用之日期區間須滿足 endDate >= startDate 且不超過 90 天（對齊 02_02/D-06、D-10）。"""
    if end_date < start_date:
        raise BusinessException(
            code=ErrorCode.SCHEDULE_DATE_RANGE_INVALID,
            message_key="errors.schedule.dateRangeInvalid",
            status_code=400,
        )
    days_span = (end_date - start_date).days + 1
    if days_span > MAX_SCHEDULE_DATE_RANGE_DAYS:
        raise BusinessException(
            code=ErrorCode.SCHEDULE_DATE_RANGE_INVALID,
            message_key="errors.schedule.dateRangeInvalid",
            status_code=400,
            details={"maxDays": MAX_SCHEDULE_DATE_RANGE_DAYS, "requestedDays": days_span},
        )


def build_taipei_timestamps(
    session_date: date,
    start_time: time,
    end_time: time,
) -> tuple[datetime, datetime]:
    """依診所當地時區 Asia/Taipei 衍生精確 TIMESTAMPTZ（對齊 02_02/D-09）。"""
    starts_at = datetime.combine(session_date, start_time, tzinfo=TAIPEI_TZ).astimezone(UTC)
    ends_at = datetime.combine(session_date, end_time, tzinfo=TAIPEI_TZ).astimezone(UTC)
    return starts_at, ends_at


def time_ranges_overlap(start_a: time, end_a: time, start_b: time, end_b: time) -> bool:
    """半開區間 [start, end) 嚴格交錯判定（12:00 接 12:00 回 False，絕不誤判交錯，對齊 02_02/D-03）。"""
    return start_a < end_b and start_b < end_a


def compute_shift_overlap_groups(
    shifts: Sequence[ShiftTemplateModel],
) -> list[ShiftOverlapGroupDto]:
    """依啟用中班別之半開區間交錯連通元件，計算交錯派單群組清單（對齊 02_02/D-03）。"""
    active = sorted(
        (shift for shift in shifts if shift.is_active),
        key=lambda item: (
            item.start_time,
            item.end_time,
            item.sort_order,
            item.created_at,
            item.id,
        ),
    )
    if len(active) < 2:
        return []

    adjacency: dict[UUID, list[int]] = {shift.id: [] for shift in active}
    for i in range(len(active)):
        for j in range(i + 1, len(active)):
            if time_ranges_overlap(
                active[i].start_time,
                active[i].end_time,
                active[j].start_time,
                active[j].end_time,
            ):
                adjacency[active[i].id].append(j)
                adjacency[active[j].id].append(i)

    visited: set[int] = set()
    groups: list[ShiftOverlapGroupDto] = []
    for idx in range(len(active)):
        if idx in visited:
            continue
        if not adjacency[active[idx].id]:
            visited.add(idx)
            continue

        queue: deque[int] = deque([idx])
        visited.add(idx)
        component_indices: list[int] = []
        while queue:
            current = queue.popleft()
            component_indices.append(current)
            for neighbor in adjacency[active[current].id]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)

        if len(component_indices) >= 2:
            component_indices.sort()
            members = [
                ShiftOverlapMemberDto(
                    id=active[member_idx].id,
                    name=active[member_idx].name,
                    start_time=format_hhmm(active[member_idx].start_time),
                    end_time=format_hhmm(active[member_idx].end_time),
                    overlap_priority=active[member_idx].overlap_priority,
                )
                for member_idx in component_indices
            ]
            groups.append(
                ShiftOverlapGroupDto(
                    member_ids=[member.id for member in members],
                    members=members,
                )
            )
    return groups


def to_room_dto(room: ClinicRoomModel) -> ClinicRoomDto:
    return ClinicRoomDto(
        id=room.id,
        name=room.name,
        room_code=room.room_code,
        description=room.description,
        sort_order=room.sort_order,
        is_active=room.is_active,
        created_at=room.created_at,
        updated_at=room.updated_at,
    )


def to_shift_template_dto(shift: ShiftTemplateModel) -> ShiftTemplateDto:
    return ShiftTemplateDto(
        id=shift.id,
        code=shift.code,
        name=shift.name,
        start_time=format_hhmm(shift.start_time),
        end_time=format_hhmm(shift.end_time),
        overlap_priority=shift.overlap_priority,
        sort_order=shift.sort_order,
        is_active=shift.is_active,
        created_at=shift.created_at,
        updated_at=shift.updated_at,
    )


def to_clinic_session_dto(model: ClinicSessionModel) -> ClinicSessionDto:
    return ClinicSessionDto(
        id=model.id,
        session_date=model.session_date,
        room_id=model.room_id,
        room_name_snapshot=model.room_name_snapshot,
        shift_template_id=model.shift_template_id,
        shift_name_snapshot=model.shift_name_snapshot,
        start_time=format_hhmm(model.start_time),
        end_time=format_hhmm(model.end_time),
        starts_at=model.starts_at,
        ends_at=model.ends_at,
        practitioner_id=model.practitioner_id,
        practitioner_name_snapshot=model.practitioner_name_snapshot,
        practitioner_role_snapshot=model.practitioner_role_snapshot,
        max_quota=model.max_quota,
        next_sequence_no=model.next_sequence_no,
        status=SessionStatus(model.status),
        source_weekly_template_id=model.source_weekly_template_id,
        notes=model.notes,
        suspended_at=model.suspended_at,
        suspend_reason=model.suspend_reason,
        closed_at=model.closed_at,
        created_at=model.created_at,
        updated_at=model.updated_at,
    )


def build_weekly_template_dto(
    *,
    template: WeeklyScheduleTemplateModel,
    room: ClinicRoomModel | None,
    shift: ShiftTemplateModel | None,
    practitioner_status: StaffPractitionerStatusDto | None,
) -> WeeklyScheduleTemplateDto:
    room_is_active = room.is_active if room is not None else False
    shift_is_active = shift.is_active if shift is not None else False
    practitioner_is_eligible = (
        practitioner_status.is_eligible if practitioner_status is not None else False
    )
    has_inactive_reference = (
        (not room_is_active) or (not shift_is_active) or (not practitioner_is_eligible)
    )
    return WeeklyScheduleTemplateDto(
        id=template.id,
        day_of_week=template.day_of_week,
        shift_template_id=template.shift_template_id,
        shift_name=shift.name if shift is not None else "—",
        shift_start_time=format_hhmm(shift.start_time) if shift is not None else "00:00",
        shift_end_time=format_hhmm(shift.end_time) if shift is not None else "00:00",
        shift_is_active=shift_is_active,
        room_id=template.room_id,
        room_name=room.name if room is not None else "—",
        room_is_active=room_is_active,
        practitioner_id=template.practitioner_id,
        practitioner_name=practitioner_status.display_name
        if practitioner_status is not None
        else "—",
        practitioner_is_eligible=practitioner_is_eligible,
        default_max_quota=template.default_max_quota,
        notes=template.notes,
        is_active=template.is_active,
        has_inactive_reference=has_inactive_reference,
        created_at=template.created_at,
        updated_at=template.updated_at,
    )


class ScheduleQueryService:
    """排班模組唯讀查詢服務（零跨模組依賴，供本模組與未來 02_03 掛號／02_04 候診／04 護理派單／06 FHIR 安全匯入）。"""

    def __init__(
        self,
        uow: UnitOfWork,
        room_repository: ClinicRoomRepository,
        shift_template_repository: ShiftTemplateRepository,
        weekly_template_repository: WeeklyScheduleTemplateRepository,
        session_repository: ClinicSessionRepository,
    ) -> None:
        self._uow = uow
        self._room_repository = room_repository
        self._shift_template_repository = shift_template_repository
        self._weekly_template_repository = weekly_template_repository
        self._session_repository = session_repository

    async def list_rooms(
        self,
        *,
        clinic_id: UUID,
        include_inactive: bool = True,
        session: AsyncSession | None = None,
    ) -> ClinicRoomListResponseDto:
        if session is not None:
            rooms = await self._room_repository.list_by_clinic(
                session, clinic_id=clinic_id, include_inactive=include_inactive
            )
            return ClinicRoomListResponseDto(items=[to_room_dto(r) for r in rooms])
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            rooms = await self._room_repository.list_by_clinic(
                read_session, clinic_id=clinic_id, include_inactive=include_inactive
            )
            return ClinicRoomListResponseDto(items=[to_room_dto(r) for r in rooms])

    async def count_all_shift_templates(
        self,
        *,
        clinic_id: UUID,
        session: AsyncSession | None = None,
    ) -> int:
        if session is not None:
            return await self._shift_template_repository.count_all_by_clinic(
                session, clinic_id=clinic_id
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._shift_template_repository.count_all_by_clinic(
                read_session, clinic_id=clinic_id
            )

    async def list_shift_templates(
        self,
        *,
        clinic_id: UUID,
        include_inactive: bool = True,
        session: AsyncSession | None = None,
    ) -> ShiftTemplateListResponseDto:
        """查詢本診所動態班別並計算所有啟用中班別之半開區間交錯群組（對齊 02_02/D-03）。"""
        if session is not None:
            return await self._load_shift_templates(
                session, clinic_id=clinic_id, include_inactive=include_inactive
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_shift_templates(
                read_session, clinic_id=clinic_id, include_inactive=include_inactive
            )

    async def _load_shift_templates(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        include_inactive: bool,
    ) -> ShiftTemplateListResponseDto:
        all_shifts = await self._shift_template_repository.list_by_clinic(
            session, clinic_id=clinic_id, include_inactive=True
        )
        overlap_groups = compute_shift_overlap_groups(all_shifts)
        visible_shifts = all_shifts if include_inactive else [s for s in all_shifts if s.is_active]
        return ShiftTemplateListResponseDto(
            items=[to_shift_template_dto(s) for s in visible_shifts],
            has_overlaps=len(overlap_groups) > 0,
            overlap_groups=overlap_groups,
        )

    async def load_weekly_templates_raw(
        self,
        *,
        clinic_id: UUID,
        session: AsyncSession | None = None,
    ) -> tuple[
        list[WeeklyScheduleTemplateModel],
        dict[UUID, ClinicRoomModel],
        dict[UUID, ShiftTemplateModel],
    ]:
        if session is not None:
            return await self._load_weekly_templates_raw_in_session(session, clinic_id=clinic_id)
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._load_weekly_templates_raw_in_session(
                read_session, clinic_id=clinic_id
            )

    async def _load_weekly_templates_raw_in_session(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
    ) -> tuple[
        list[WeeklyScheduleTemplateModel],
        dict[UUID, ClinicRoomModel],
        dict[UUID, ShiftTemplateModel],
    ]:
        templates = await self._weekly_template_repository.list_by_clinic(
            session, clinic_id=clinic_id
        )
        room_ids = list({item.room_id for item in templates})
        shift_ids = list({item.shift_template_id for item in templates})
        rooms_map = await self._room_repository.list_by_ids(
            session, clinic_id=clinic_id, room_ids=room_ids
        )
        shifts_map = await self._shift_template_repository.list_by_ids(
            session, clinic_id=clinic_id, shift_template_ids=shift_ids
        )
        return templates, rooms_map, shifts_map

    def assemble_weekly_template_list(
        self,
        *,
        templates: Sequence[WeeklyScheduleTemplateModel],
        rooms_map: Mapping[UUID, ClinicRoomModel],
        shifts_map: Mapping[UUID, ShiftTemplateModel],
        practitioner_statuses: Mapping[UUID, StaffPractitionerStatusDto],
    ) -> WeeklyScheduleTemplateListResponseDto:
        """組裝每週固定門診表範本並依 day_of_week ASC, shift.start_time ASC, room.sort_order ASC 穩定排序。"""
        sorted_templates = sorted(
            templates,
            key=lambda item: (
                item.day_of_week,
                shifts_map[item.shift_template_id].start_time
                if item.shift_template_id in shifts_map
                else time(23, 59),
                rooms_map[item.room_id].sort_order if item.room_id in rooms_map else 9999,
                item.created_at,
                item.id,
            ),
        )
        return WeeklyScheduleTemplateListResponseDto(
            items=[
                build_weekly_template_dto(
                    template=item,
                    room=rooms_map.get(item.room_id),
                    shift=shifts_map.get(item.shift_template_id),
                    practitioner_status=practitioner_statuses.get(item.practitioner_id),
                )
                for item in sorted_templates
            ]
        )

    async def list_sessions(
        self,
        *,
        clinic_id: UUID,
        start_date: date,
        end_date: date,
        room_id: UUID | None = None,
        practitioner_id: UUID | None = None,
        status: SessionStatus | None = None,
        session: AsyncSession | None = None,
    ) -> ClinicSessionListResponseDto:
        """依日期區間與選填條件查詢門診診次清單（含完整歷史快照，供排班／掛號／候診共用）。"""
        if session is not None:
            models = await self._session_repository.list_by_clinic_and_range(
                session,
                clinic_id=clinic_id,
                start_date=start_date,
                end_date=end_date,
                room_id=room_id,
                practitioner_id=practitioner_id,
                status=status,
            )
            return ClinicSessionListResponseDto(items=[to_clinic_session_dto(m) for m in models])
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            models = await self._session_repository.list_by_clinic_and_range(
                read_session,
                clinic_id=clinic_id,
                start_date=start_date,
                end_date=end_date,
                room_id=room_id,
                practitioner_id=practitioner_id,
                status=status,
            )
            return ClinicSessionListResponseDto(items=[to_clinic_session_dto(m) for m in models])

    async def get_session_by_id(
        self,
        *,
        clinic_id: UUID,
        session_id: UUID,
        session: AsyncSession | None = None,
    ) -> ClinicSessionDto | None:
        """供後續 02_03 掛號與 02_04 候診跨 Boundary 唯讀查詢單一診次快照與狀態。"""
        if session is not None:
            model = await self._session_repository.get_by_id(
                session, clinic_id=clinic_id, session_id=session_id
            )
            return to_clinic_session_dto(model) if model is not None else None
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            model = await self._session_repository.get_by_id(
                read_session, clinic_id=clinic_id, session_id=session_id
            )
            return to_clinic_session_dto(model) if model is not None else None

    async def get_sessions_by_ids(
        self,
        *,
        clinic_id: UUID,
        session_ids: Sequence[UUID],
        session: AsyncSession | None = None,
    ) -> dict[UUID, ClinicSessionDto]:
        """跨 Boundary 批次唯讀查詢多筆診次快照（對齊 02_03/D-01）。"""
        unique_ids = list(set(session_ids))
        if not unique_ids:
            return {}
        if session is not None:
            models = await self._session_repository.list_by_ids(
                session, clinic_id=clinic_id, session_ids=unique_ids
            )
            return {sid: to_clinic_session_dto(m) for sid, m in models.items()}
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            models = await self._session_repository.list_by_ids(
                read_session, clinic_id=clinic_id, session_ids=unique_ids
            )
            return {sid: to_clinic_session_dto(m) for sid, m in models.items()}

    async def list_session_ids_by_date_range(
        self,
        *,
        clinic_id: UUID,
        start_date: date | None,
        end_date: date | None,
        session: AsyncSession | None = None,
    ) -> list[UUID]:
        """跨 Boundary 依日期區間查詢診次 ID 清單（供掛號清單 startDate/endDate 篩選）。"""
        if session is not None:
            return await self._session_repository.list_ids_by_clinic_and_date_range(
                session, clinic_id=clinic_id, start_date=start_date, end_date=end_date
            )
        async with self._uow.read_session(clinic_id=clinic_id) as read_session:
            return await self._session_repository.list_ids_by_clinic_and_date_range(
                read_session, clinic_id=clinic_id, start_date=start_date, end_date=end_date
            )
