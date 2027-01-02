from enum import StrEnum

MAX_REGISTRATION_DATE_RANGE_DAYS = 90
QUEUE_RANK_STEP = 1000


class RegistrationType(StrEnum):
    """雙軌掛號類型（對齊 02_03/D-02、TC-035）。"""

    APPOINTMENT = "APPOINTMENT"
    WALK_IN = "WALK_IN"


class RegistrationStatus(StrEnum):
    """掛號完整 8 態狀態機（一次鋪齊 02_03 與 02_04 候診／軟關機，對齊 02_03/D-02）。"""

    BOOKED = "BOOKED"
    SUSPENDED_PENDING_RESCHEDULE = "SUSPENDED_PENDING_RESCHEDULE"
    CHECKED_IN = "CHECKED_IN"
    SKIPPED = "SKIPPED"
    IN_CONSULTATION = "IN_CONSULTATION"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    NO_SHOW = "NO_SHOW"


class VisitType(StrEnum):
    """初診／複診判定結果（由 VisitTypeClassifierPolicy 策略層產出，對齊 02_03/D-05、TC-038）。"""

    FIRST_VISIT = "FIRST_VISIT"
    RETURN_VISIT = "RETURN_VISIT"


class CoverageType(StrEnum):
    """給付身分類型（Phase 1 預留欄位，對齊 PRD 06 Coverage 與未來健保申報，對齊 02_03/D-02）。"""

    SELF_PAY = "SELF_PAY"
    NHI = "NHI"


# 有效佔位狀態集合（排除退掛與未到；用於名額上限計算與同診次防重掛，對齊 02_03/D-08）
ACTIVE_REGISTRATION_STATUS_VALUES: tuple[str, ...] = (
    RegistrationStatus.BOOKED.value,
    RegistrationStatus.SUSPENDED_PENDING_RESCHEDULE.value,
    RegistrationStatus.CHECKED_IN.value,
    RegistrationStatus.SKIPPED.value,
    RegistrationStatus.IN_CONSULTATION.value,
    RegistrationStatus.COMPLETED.value,
)

# 尚未進入診間之可異動狀態（允許退掛、改掛，並於代診時自動跟隨診次當班主診，對齊 02_03/D-02、D-09）
UNCONSULTED_REGISTRATION_STATUS_VALUES: tuple[str, ...] = (
    RegistrationStatus.BOOKED.value,
    RegistrationStatus.SUSPENDED_PENDING_RESCHEDULE.value,
    RegistrationStatus.CHECKED_IN.value,
    RegistrationStatus.SKIPPED.value,
)

# 診次停診時須由處置策略轉入「暫停／待改約」之未進診間狀態（排除已暫停、看診中與已完成，對齊 02_03/D-04）
SUSPEND_ELIGIBLE_STATUS_VALUES: tuple[str, ...] = (
    RegistrationStatus.BOOKED.value,
    RegistrationStatus.CHECKED_IN.value,
    RegistrationStatus.SKIPPED.value,
)

# 終態集合（不可再改掛或退掛，對齊 02_03/D-09）
TERMINAL_REGISTRATION_STATUSES: frozenset[RegistrationStatus] = frozenset(
    {
        RegistrationStatus.COMPLETED,
        RegistrationStatus.CANCELLED,
        RegistrationStatus.NO_SHOW,
    }
)
