from datetime import date, datetime, time
from uuid import UUID

from pydantic import Field

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.clinic_role import ClinicRole
from medhub_api.modules.schedule.enums.schedule_enums import (
    SessionStatus,
    WeeklyTemplateApplySkipReason,
)


def format_hhmm(value: time) -> str:
    """將 Python time 統一格式化為 HH:MM 字串（與 HTML time input 及顯示規範對齊）。"""
    return value.strftime("%H:%M")


# ---------------------------------------------------------------------------
# 群組 1：診間維護（Rooms）
# ---------------------------------------------------------------------------


class ClinicRoomDto(BaseDto):
    """單一診間資料（對齊 02_02/D-02）。"""

    id: UUID
    name: str
    room_code: str | None
    description: str | None
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ClinicRoomListResponseDto(BaseDto):
    """診間清單回應。"""

    items: list[ClinicRoomDto]


class CreateRoomRequestDto(BaseDto):
    """新增診間請求。"""

    name: str = Field(min_length=1, max_length=60)
    room_code: str | None = Field(default=None, max_length=32)
    description: str | None = Field(default=None, max_length=200)
    sort_order: int = Field(default=0, ge=0, le=9999)


class UpdateRoomRequestDto(BaseDto):
    """編輯或軟停用／重新啟用診間請求（支援 model_fields_set 傳 null 清空簡碼／說明）。"""

    name: str | None = Field(default=None, min_length=1, max_length=60)
    room_code: str | None = Field(default=None, max_length=32)
    description: str | None = Field(default=None, max_length=200)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    is_active: bool | None = None


# ---------------------------------------------------------------------------
# 群組 2：動態班別時段與交錯派單優先序（Shift Templates）
# ---------------------------------------------------------------------------


class ShiftTemplateDto(BaseDto):
    """單一動態班別時段模板。"""

    id: UUID
    code: str | None
    name: str
    start_time: str
    end_time: str
    overlap_priority: int
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ShiftOverlapMemberDto(BaseDto):
    """時間交錯群組內單一班別摘要。"""

    id: UUID
    name: str
    start_time: str
    end_time: str
    overlap_priority: int


class ShiftOverlapGroupDto(BaseDto):
    """真正半開區間 [start, end) 交錯之啟用班別群組（對齊 02_02/D-03）。"""

    member_ids: list[UUID]
    members: list[ShiftOverlapMemberDto]


class ShiftTemplateListResponseDto(BaseDto):
    """班別清單與交錯群組回應。"""

    items: list[ShiftTemplateDto]
    has_overlaps: bool
    overlap_groups: list[ShiftOverlapGroupDto]


class ShiftTemplateMutationResponseDto(BaseDto):
    """新增／編輯班別後回傳單筆結果與最新交錯群組。"""

    item: ShiftTemplateDto
    has_overlaps: bool
    overlap_groups: list[ShiftOverlapGroupDto]


class CreateShiftTemplateRequestDto(BaseDto):
    """新增自訂動態班別請求。"""

    name: str = Field(min_length=1, max_length=60)
    start_time: time
    end_time: time
    overlap_priority: int | None = Field(default=None, ge=1, le=999)
    sort_order: int = Field(default=0, ge=0, le=9999)


class UpdateShiftTemplateRequestDto(BaseDto):
    """編輯或軟停用／重啟班別模板請求（絕不影響既有歷史診次 E11）。"""

    name: str | None = Field(default=None, min_length=1, max_length=60)
    start_time: time | None = None
    end_time: time | None = None
    overlap_priority: int | None = Field(default=None, ge=1, le=999)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    is_active: bool | None = None


class ShiftOverlapPriorityItemDto(BaseDto):
    """批次更新交錯優先序單筆項目。"""

    shift_template_id: UUID
    overlap_priority: int = Field(ge=1, le=999)


class UpdateShiftOverlapPrioritiesRequestDto(BaseDto):
    """批次原子更新交錯班別優先序請求（支援 1 ↔ 2 一鍵互換）。"""

    items: list[ShiftOverlapPriorityItemDto] = Field(min_length=1)


# ---------------------------------------------------------------------------
# 群組 3：主診人員選單、每週固定門診範本與一鍵冪等套用
# ---------------------------------------------------------------------------


class SchedulablePractitionerItemDto(BaseDto):
    """可開診主診人員選單項目（由 ENCOUNTER_WRITE 驅動，對齊 02_02/D-04）。"""

    id: UUID
    display_name: str
    primary_role: ClinicRole
    roles: list[ClinicRole]
    job_title: str | None


class SchedulablePractitionerListResponseDto(BaseDto):
    """可開診主診人員選單回應。"""

    items: list[SchedulablePractitionerItemDto]


class PractitionerOverlapWarningDto(BaseDto):
    """同主診人員同時段跨多診間之溫和軟提示項目（絕不硬阻擋，對齊 02_02/D-05）。"""

    practitioner_id: UUID
    practitioner_name: str
    target_date: date | None = None
    day_of_week: int | None = None
    conflicting_room_name: str
    conflicting_shift_name: str
    conflicting_start_time: str
    conflicting_end_time: str
    conflicting_id: UUID


class WeeklyScheduleTemplateDto(BaseDto):
    """單條每週固定門診表範本規則（附關聯項目啟用狀態與 hasInactiveReference 警示）。"""

    id: UUID
    day_of_week: int
    shift_template_id: UUID
    shift_name: str
    shift_start_time: str
    shift_end_time: str
    shift_is_active: bool
    room_id: UUID
    room_name: str
    room_is_active: bool
    practitioner_id: UUID
    practitioner_name: str
    practitioner_is_eligible: bool
    default_max_quota: int | None
    notes: str | None
    is_active: bool
    has_inactive_reference: bool
    created_at: datetime
    updated_at: datetime


class WeeklyScheduleTemplateListResponseDto(BaseDto):
    """每週固定門診表範本清單回應。"""

    items: list[WeeklyScheduleTemplateDto]


class WeeklyScheduleTemplateMutationResponseDto(BaseDto):
    """新增／編輯週表規則回應（含同主診跨診間軟提示）。"""

    item: WeeklyScheduleTemplateDto
    practitioner_overlap_warnings: list[PractitionerOverlapWarningDto]


class CreateWeeklyTemplateRequestDto(BaseDto):
    """新增每週固定門診範本規則請求。"""

    day_of_week: int = Field(ge=1, le=7)
    shift_template_id: UUID
    room_id: UUID
    practitioner_id: UUID
    default_max_quota: int | None = Field(default=None, ge=1, le=9999)
    notes: str | None = Field(default=None, max_length=200)


class UpdateWeeklyTemplateRequestDto(BaseDto):
    """編輯每週固定門診範本規則請求（支援 model_fields_set 傳 null 清空名額上限與備註）。"""

    day_of_week: int | None = Field(default=None, ge=1, le=7)
    shift_template_id: UUID | None = None
    room_id: UUID | None = None
    practitioner_id: UUID | None = None
    default_max_quota: int | None = Field(default=None, ge=1, le=9999)
    notes: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None


class ApplyWeeklyTemplatesRequestDto(BaseDto):
    """一鍵冪等套用週表範本請求（單次上限 90 天）。"""

    start_date: date
    end_date: date


# ---------------------------------------------------------------------------
# 群組 4：門診診次管理、整診代診與停診骨架
# ---------------------------------------------------------------------------


class ClinicSessionDto(BaseDto):
    """單一門診診次（全歷史快照欄位 ＋ 狀態機 ＋ 預留發號計數）。"""

    id: UUID
    session_date: date
    room_id: UUID
    room_name_snapshot: str
    shift_template_id: UUID | None
    shift_name_snapshot: str
    start_time: str
    end_time: str
    starts_at: datetime
    ends_at: datetime
    practitioner_id: UUID
    practitioner_name_snapshot: str
    practitioner_role_snapshot: str
    max_quota: int | None
    next_sequence_no: int
    status: SessionStatus
    source_weekly_template_id: UUID | None
    notes: str | None
    suspended_at: datetime | None
    suspend_reason: str | None
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ClinicSessionListResponseDto(BaseDto):
    """門診診次清單回應。"""

    items: list[ClinicSessionDto]


class ClinicSessionMutationResponseDto(BaseDto):
    """開診／代診回應（含同主診跨診間軟提示與代診自然連動未看診掛號數，對齊 02_02/D-05、02_03/D-02）。"""

    item: ClinicSessionDto
    practitioner_overlap_warnings: list[PractitionerOverlapWarningDto]
    linked_unconsulted_count: int = 0


class SuspendSessionResponseDto(BaseDto):
    """診次停診／優雅停診收尾回應（含受影響轉待改約筆數與看診中筆數，對齊 02_03/D-03、TC-031）。"""

    item: ClinicSessionDto
    affected_registration_count: int
    in_consultation_count: int


class SkippedWeeklyTemplateItemDto(BaseDto):
    """週表一鍵套用時跳過單筆之明細。"""

    session_date: date
    day_of_week: int
    weekly_template_id: UUID
    room_name: str
    shift_name: str
    practitioner_name: str
    reason: WeeklyTemplateApplySkipReason


class ApplyWeeklyTemplatesResponseDto(BaseDto):
    """週表一鍵冪等套用摘要回應（對齊 02_02/D-06、TC-029）。"""

    start_date: date
    end_date: date
    created_count: int
    skipped_overlap_count: int
    skipped_inactive_count: int
    created_sessions: list[ClinicSessionDto]
    skipped_items: list[SkippedWeeklyTemplateItemDto]
    practitioner_overlap_warnings: list[PractitionerOverlapWarningDto]


class CreateSessionRequestDto(BaseDto):
    """開設單一門診診次請求（支援套用班別模板或完全臨時自訂時段）。"""

    session_date: date
    room_id: UUID
    practitioner_id: UUID
    shift_template_id: UUID | None = None
    shift_name: str | None = Field(default=None, min_length=1, max_length=60)
    start_time: time | None = None
    end_time: time | None = None
    max_quota: int | None = Field(default=None, ge=1, le=9999)
    notes: str | None = Field(default=None, max_length=200)


class UpdateSessionRequestDto(BaseDto):
    """編輯 OPEN 診次之名額上限（可傳 null 改不限額）與備註請求。"""

    max_quota: int | None = Field(default=None, ge=1, le=9999)
    notes: str | None = Field(default=None, max_length=200)


class SubstituteSessionPractitionerRequestDto(BaseDto):
    """整診代診請求（更換當班主診人員）。"""

    practitioner_id: UUID
    reason: str | None = Field(default=None, max_length=200)


class SuspendSessionRequestDto(BaseDto):
    """停診請求（有看診中病患時須帶 confirmWithActiveConsultation=true 轉 SUSPENDING 收尾，對齊 02_03/D-03）。"""

    reason: str | None = Field(default=None, max_length=200)
    confirm_with_active_consultation: bool = False
