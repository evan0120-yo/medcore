from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import pytest

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.schedule.models.shift_template_model import ShiftTemplateModel
from medhub_api.modules.schedule.services.queries.schedule_query_service import (
    build_taipei_timestamps,
    compute_shift_overlap_groups,
    time_ranges_overlap,
    validate_date_range,
    validate_time_range,
)


def _make_shift(
    name: str,
    start: time,
    end: time,
    *,
    priority: int = 1,
    is_active: bool = True,
) -> ShiftTemplateModel:
    now = datetime.now(UTC)
    return ShiftTemplateModel(
        id=uuid4(),
        clinic_id=uuid4(),
        code=None,
        name=name,
        start_time=start,
        end_time=end,
        overlap_priority=priority,
        sort_order=0,
        is_active=is_active,
        created_at=now,
        updated_at=now,
    )


# 測試原因／保護點（02_02/D-03）：保護半開區間 [start, end) 交錯判定不誤判緊鄰邊界（12:00 接 12:00 絕非交錯），僅真正重疊（如 08:30-12:00 與 11:45-15:00）才回傳交錯群組，且已停用班別不計入交錯。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §關鍵流程與狀態機 #2（對齊 02_02/D-03）
def test_half_open_shift_overlap_detection_and_groups() -> None:
    assert time_ranges_overlap(time(8, 30), time(12, 0), time(12, 0), time(15, 0)) is False
    assert time_ranges_overlap(time(8, 30), time(12, 0), time(11, 45), time(15, 0)) is True

    morning = _make_shift("早診", time(8, 30), time(12, 0), priority=1)
    tight_afternoon = _make_shift("緊鄰午診", time(12, 0), time(15, 30), priority=1)
    assert compute_shift_overlap_groups([morning, tight_afternoon]) == []

    overlap_afternoon = _make_shift("提早午診", time(11, 45), time(15, 30), priority=2)
    inactive_overlap = _make_shift(
        "停用特診", time(10, 0), time(13, 0), priority=1, is_active=False
    )
    evening = _make_shift("晚診", time(18, 30), time(21, 30), priority=1)

    groups = compute_shift_overlap_groups([morning, overlap_afternoon, inactive_overlap, evening])
    assert len(groups) == 1
    assert [member.name for member in groups[0].members] == ["早診", "提早午診"]
    assert [member.overlap_priority for member in groups[0].members] == [1, 2]


# 測試原因／保護點（TC-032、02_02/D-09）：保護當日門診時間區間限制 end_time > start_time（含相等與倒掛必拋 400 SCHEDULE_INVALID_TIME_RANGE）與 Asia/Taipei 轉 UTC 時間戳精確性。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §關鍵流程與狀態機 #2、#3（對齊 02_02/D-09）
def test_time_range_validation_and_taipei_timestamp_conversion() -> None:
    validate_time_range(time(8, 30), time(12, 0))

    for bad_start, bad_end in [(time(12, 0), time(8, 30)), (time(9, 0), time(9, 0))]:
        with pytest.raises(BusinessException) as exc_info:
            validate_time_range(bad_start, bad_end)
        assert exc_info.value.status_code == 400
        assert exc_info.value.code == ErrorCode.SCHEDULE_INVALID_TIME_RANGE

    starts_at, ends_at = build_taipei_timestamps(date(2027, 1, 2), time(8, 30), time(12, 0))
    # Asia/Taipei = UTC+8 -> 08:30 Taipei == 00:30 UTC, 12:00 Taipei == 04:00 UTC
    assert starts_at == datetime(2027, 1, 2, 0, 30, tzinfo=UTC)
    assert ends_at == datetime(2027, 1, 2, 4, 0, tzinfo=UTC)


# 測試原因／保護點（02_02/D-06、D-10）：保護日期區間查詢與週表套用單次上限 90 天防呆，超過 90 天或起迄倒掛一律拋 400 SCHEDULE_DATE_RANGE_INVALID。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/02_診間班別與門診排班/開發文件.md §API #13、#14（對齊 02_02/D-10）
def test_date_range_validation_90_day_limit() -> None:
    start = date(2027, 1, 1)
    # 含首尾剛好 90 天允許通過
    validate_date_range(start, start + timedelta(days=89))

    # 91 天必須回 400 SCHEDULE_DATE_RANGE_INVALID
    with pytest.raises(BusinessException) as exc_91:
        validate_date_range(start, start + timedelta(days=90))
    assert exc_91.value.status_code == 400
    assert exc_91.value.code == ErrorCode.SCHEDULE_DATE_RANGE_INVALID

    # 結束早於開始必回 400 SCHEDULE_DATE_RANGE_INVALID
    with pytest.raises(BusinessException) as exc_rev:
        validate_date_range(start, start - timedelta(days=1))
    assert exc_rev.value.status_code == 400
    assert exc_rev.value.code == ErrorCode.SCHEDULE_DATE_RANGE_INVALID
