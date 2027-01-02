from dataclasses import dataclass
from datetime import time
from enum import StrEnum
from zoneinfo import ZoneInfo

TAIPEI_TZ = ZoneInfo("Asia/Taipei")
MAX_SCHEDULE_DATE_RANGE_DAYS = 90


class SessionStatus(StrEnum):
    """門診診次生命週期狀態（對齊 02_02/D-07、02_03/D-03，預留 02_04 軟關機狀態）。"""

    OPEN = "OPEN"
    SUSPENDING = "SUSPENDING"
    CLOSED_FOR_NEW = "CLOSED_FOR_NEW"
    SUSPENDED = "SUSPENDED"


class WeeklyTemplateApplySkipReason(StrEnum):
    """週表範本一鍵套用跳過原因（對齊 02_02/D-06、TC-029）。"""

    OVERLAP = "OVERLAP"
    INACTIVE_ROOM = "INACTIVE_ROOM"
    INACTIVE_SHIFT = "INACTIVE_SHIFT"
    INELIGIBLE_PRACTITIONER = "INELIGIBLE_PRACTITIONER"


@dataclass(frozen=True, slots=True)
class DefaultShiftTemplateSpec:
    """診所出廠預設三段班別範本規格（後台可自由改名、改時間、停用與無限新增，對齊 02_02/D-03）。"""

    code: str
    name: str
    start_time: time
    end_time: time
    overlap_priority: int
    sort_order: int


DEFAULT_SHIFT_TEMPLATES: tuple[DefaultShiftTemplateSpec, ...] = (
    DefaultShiftTemplateSpec(
        code="MORNING",
        name="早診",
        start_time=time(8, 30),
        end_time=time(12, 0),
        overlap_priority=1,
        sort_order=10,
    ),
    DefaultShiftTemplateSpec(
        code="AFTERNOON",
        name="午診",
        start_time=time(14, 0),
        end_time=time(17, 30),
        overlap_priority=1,
        sort_order=20,
    ),
    DefaultShiftTemplateSpec(
        code="EVENING",
        name="晚診",
        start_time=time(18, 30),
        end_time=time(21, 30),
        overlap_priority=1,
        sort_order=30,
    ),
)
