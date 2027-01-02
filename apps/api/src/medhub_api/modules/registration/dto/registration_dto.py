from datetime import date, datetime, time
from uuid import UUID

from pydantic import Field

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.modules.patient.enums.patient_enums import AllergyStatus, PatientGender
from medhub_api.modules.registration.enums.registration_enums import (
    RegistrationStatus,
    RegistrationType,
    VisitType,
)
from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus


class RegistrationSessionSummaryDto(BaseDto):
    """掛號用診次即時名額摘要 DTO（含有效掛號數、剩餘名額、滿額旗標與收尾計數，對齊 02_03 API #3）。"""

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
    notes: str | None
    suspended_at: datetime | None
    suspend_reason: str | None
    active_count: int
    remaining_quota: int | None
    is_full: bool
    pending_reschedule_count: int
    in_consultation_count: int
    completed_count: int


class RegistrationSessionListResponseDto(BaseDto):
    """掛號用診次即時名額摘要清單回應。"""

    items: list[RegistrationSessionSummaryDto]


class RegistrationItemDto(BaseDto):
    """單筆掛號項目 DTO（嚴守防窺零明文、含初／複診策略判定與動態／鎖定生效主診，對齊 02_03 API #4）。"""

    id: UUID
    session_id: UUID
    sequence_no: int
    queue_rank: int
    registration_type: RegistrationType
    status: RegistrationStatus
    appointment_time: str | None
    is_overbooked: bool
    visit_type: VisitType
    notes: str | None
    patient_id: UUID
    patient_chart_no: str
    patient_name: str
    patient_gender: PatientGender
    patient_birth_date: date
    patient_phone: str | None
    has_clinical_alert: bool
    patient_allergy_status: AllergyStatus
    session_date: date
    room_id: UUID
    room_name_snapshot: str
    shift_name_snapshot: str
    start_time: str
    end_time: str
    session_status: SessionStatus
    session_suspend_reason: str | None
    effective_practitioner_id: UUID
    effective_practitioner_name: str
    effective_practitioner_role: str
    practitioner_locked: bool
    checked_in_at: datetime | None
    suspended_at: datetime | None
    cancelled_at: datetime | None
    cancel_reason: str | None
    created_at: datetime
    updated_at: datetime


class RegistrationListResponseDto(BaseDto):
    """掛號清單／停診待改約聯絡清單回應。"""

    items: list[RegistrationItemDto]


class RegistrationRescheduleLogDto(BaseDto):
    """單筆改掛歷史軌跡項目 DTO（對齊 02_03/D-06、TC-039、TC-040）。"""

    id: UUID
    from_session_id: UUID
    from_sequence_no: int
    from_status: RegistrationStatus
    from_session_summary_snapshot: str
    to_session_id: UUID
    to_sequence_no: int
    to_status: RegistrationStatus
    to_session_summary_snapshot: str
    is_overbooked: bool
    reason: str | None
    actor_user_id: UUID
    actor_name_snapshot: str
    created_at: datetime


class RegistrationDetailResponseDto(BaseDto):
    """單筆掛號詳情回應（含改掛軌跡與登入者前端能力顯隱旗標，對齊 02_03 API #5、TC-017）。"""

    item: RegistrationItemDto
    reschedule_logs: list[RegistrationRescheduleLogDto]
    can_manage_registration: bool
    can_view_clinical_background: bool
    can_edit_clinical_background: bool
    can_view_allergies: bool
    can_edit_allergies: bool


class CreateRegistrationRequestDto(BaseDto):
    """雙軌建立掛號請求（預約／現場，對齊 02_03 API #6、TC-035～038、TC-042、TC-044）。"""

    patient_id: UUID
    session_id: UUID
    registration_type: RegistrationType
    appointment_time: time | None = None
    allow_overbook: bool = False
    notes: str | None = Field(default=None, max_length=300)


class RescheduleRegistrationRequestDto(BaseDto):
    """單筆併發原子跨診次改掛／停診待改約改約請求（對齊 02_03 API #7、TC-039～042）。"""

    target_session_id: UUID
    appointment_time: time | None = None
    allow_overbook: bool = False
    reason: str | None = Field(default=None, max_length=200)


class CancelRegistrationRequestDto(BaseDto):
    """看診前留痕退掛請求（對齊 02_03 API #8、TC-036、TC-040、TC-042）。"""

    reason: str | None = Field(default=None, max_length=200)
