from datetime import UTC, date, datetime, time, timedelta
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.registration.enums.registration_enums import (
    RegistrationStatus,
    RegistrationType,
    VisitType,
)
from medhub_api.modules.registration.services.commands.registration_command_service import (
    today_taipei,
    validate_appointment_time_in_session,
    validate_session_not_past,
)
from medhub_api.modules.registration.services.policies.reschedule_target_policy import (
    AllowAnyOpenSessionReschedulePolicy,
    RescheduleTargetContext,
)
from medhub_api.modules.registration.services.policies.visit_type_classifier_policy import (
    ClinicWideCompletedVisitPolicy,
    VisitTypeContext,
)
from medhub_api.modules.schedule.dto.schedule_dto import ClinicSessionDto
from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    SessionRegistrationCounts,
)
from medhub_api.modules.schedule.services.policies.session_suspend_policy import (
    GracefulDrainSuspendPolicy,
)
from tests.integration.auth_test_harness import (
    InMemoryDbState,
    InMemoryRegistrationRepository,
)


def _make_session_dto(
    *,
    session_date: date,
    start_time: str = "08:30",
    end_time: str = "12:00",
    status: SessionStatus = SessionStatus.OPEN,
    max_quota: int | None = 20,
) -> ClinicSessionDto:
    now = datetime.now(UTC)
    return ClinicSessionDto(
        id=uuid4(),
        session_date=session_date,
        room_id=uuid4(),
        room_name_snapshot="1 診",
        shift_template_id=None,
        shift_name_snapshot="早診",
        start_time=start_time,
        end_time=end_time,
        starts_at=now,
        ends_at=now + timedelta(hours=3),
        practitioner_id=uuid4(),
        practitioner_name_snapshot="王明德",
        practitioner_role_snapshot="DOCTOR",
        max_quota=max_quota,
        next_sequence_no=0,
        status=status,
        source_weekly_template_id=None,
        notes=None,
        suspended_at=None,
        suspend_reason=None,
        closed_at=None,
        created_at=now,
        updated_at=now,
    )


# 測試原因／保護點（02_03/D-03）：保護 SessionSuspendPolicy 優雅停診收尾策略——有看診中且未確認必拋 409 附三項計數；已確認轉 SUSPENDING 續保診間排他鎖；僅有歷史完診紀錄或零看診中直轉 SUSPENDED。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-03
def test_graceful_drain_suspend_policy() -> None:
    policy = GracefulDrainSuspendPolicy()

    # 1. 有看診中病患且未確認 -> 409 SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION 並回傳完整計數
    with pytest.raises(BusinessException) as exc_info:
        policy.decide(
            counts=SessionRegistrationCounts(
                in_consultation_count=1,
                pending_unconsulted_count=3,
                completed_count=2,
            ),
            confirm_with_active_consultation=False,
        )
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == ErrorCode.SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION
    assert exc_info.value.details == {
        "inConsultationCount": 1,
        "pendingRegistrationCount": 3,
        "completedCount": 2,
    }

    # 2. 有看診中病患且已二次確認 -> 轉 SUSPENDING（停診收尾中）
    draining_decision = policy.decide(
        counts=SessionRegistrationCounts(
            in_consultation_count=1,
            pending_unconsulted_count=3,
            completed_count=2,
        ),
        confirm_with_active_consultation=True,
    )
    assert draining_decision.target_status == SessionStatus.SUSPENDING

    # 3. 僅有已完成紀錄、無看診中 -> 絕不阻擋，直接轉 SUSPENDED
    direct_decision = policy.decide(
        counts=SessionRegistrationCounts(
            in_consultation_count=0,
            pending_unconsulted_count=2,
            completed_count=5,
        ),
        confirm_with_active_consultation=False,
    )
    assert direct_decision.target_status == SessionStatus.SUSPENDED


# 測試原因／保護點（02_03/D-11）：禁止對台北時區過去日期門診新建掛號或改掛轉入，但刻意放行「今日已過結束時間之超時門診」（如早診已 12:15 仍看診中），避免系統反殺醫療現場彈性。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §關鍵流程與狀態機（禁止對過去日期新建／改掛）
def test_validate_session_not_past_allows_today_blocks_yesterday() -> None:
    today = today_taipei()
    yesterday = today - timedelta(days=1)
    tomorrow = today + timedelta(days=1)

    # 昨日必回 409 REGISTRATION_PAST_SESSION_NOT_ALLOWED
    with pytest.raises(BusinessException) as exc_info:
        validate_session_not_past(_make_session_dto(session_date=yesterday))
    assert exc_info.value.status_code == 409
    assert exc_info.value.code == ErrorCode.REGISTRATION_PAST_SESSION_NOT_ALLOWED

    # 今日（即使設 00:00–00:30 模擬已過結束時間）與未來皆放行
    validate_session_not_past(
        _make_session_dto(session_date=today, start_time="00:00", end_time="00:30")
    )
    validate_session_not_past(_make_session_dto(session_date=tomorrow))


# 測試原因／保護點（TC-044、02_03/D-11）：精確預約時間必須落於診次半開區間 [start_time, end_time)（含起點、不含終點），確保 08:30 與 11:59 合法，而 08:29、12:00、14:00 必回 400。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §核心商業邏輯（雙軌預約時間點半開區間）
def test_validate_appointment_time_half_open_window() -> None:
    session_dto = _make_session_dto(
        session_date=today_taipei(), start_time="08:30", end_time="12:00"
    )

    # None、起點 08:30、中段 10:00、11:59 皆合法
    validate_appointment_time_in_session(None, session_dto)
    validate_appointment_time_in_session(time(8, 30), session_dto)
    validate_appointment_time_in_session(time(10, 0), session_dto)
    validate_appointment_time_in_session(time(11, 59), session_dto)

    # 08:29（早於開診）、12:00（等於結束時間半開排除）、14:00（晚於結束時間）皆拋 400
    for invalid_t in (time(8, 29), time(12, 0), time(14, 0)):
        with pytest.raises(BusinessException) as exc_info:
            validate_appointment_time_in_session(invalid_t, session_dto)
        assert exc_info.value.status_code == 400
        assert exc_info.value.code == ErrorCode.REGISTRATION_APPOINTMENT_TIME_OUT_OF_RANGE


# 測試原因／保護點（02_03/D-05、TC-038）：驗證 ClinicWideCompletedVisitPolicy 依本診所是否曾有 COMPLETED 紀錄判定初／複診，且已鎖定之 existing_snapshot 優先回傳不隨後續完診歷史改寫。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-04
async def test_clinic_wide_completed_visit_type_policy() -> None:
    state = InMemoryDbState()
    reg_repo = InMemoryRegistrationRepository(state)
    policy = ClinicWideCompletedVisitPolicy(registration_repository=reg_repo)
    dummy_session = cast(AsyncSession, object())

    clinic_id = uuid4()
    session_id = uuid4()
    room_id = uuid4()
    prac_id = uuid4()
    p_new = uuid4()
    p_returning = uuid4()

    # 種下 p_returning 一筆 COMPLETED 紀錄與 p_new 一筆 CANCELLED 紀錄（退掛不計為完診）
    await reg_repo.create(
        dummy_session,
        clinic_id=clinic_id,
        session_id=session_id,
        patient_id=p_returning,
        sequence_no=1,
        queue_rank=1000,
        registration_type=RegistrationType.APPOINTMENT.value,
        status=RegistrationStatus.COMPLETED.value,
        appointment_time=None,
        is_overbooked=False,
        notes=None,
        created_by_user_id=None,
        created_by_name_snapshot="test",
        checked_in_at=None,
    )
    await reg_repo.create(
        dummy_session,
        clinic_id=clinic_id,
        session_id=session_id,
        patient_id=p_new,
        sequence_no=2,
        queue_rank=2000,
        registration_type=RegistrationType.APPOINTMENT.value,
        status=RegistrationStatus.CANCELLED.value,
        appointment_time=None,
        is_overbooked=False,
        notes=None,
        created_by_user_id=None,
        created_by_name_snapshot="test",
        checked_in_at=None,
    )

    assert (
        await policy.classify(
            dummy_session,
            VisitTypeContext(
                clinic_id=clinic_id,
                patient_id=p_new,
                session_id=session_id,
                room_id=room_id,
                practitioner_id=prac_id,
            ),
        )
        == VisitType.FIRST_VISIT
    )
    assert (
        await policy.classify(
            dummy_session,
            VisitTypeContext(
                clinic_id=clinic_id,
                patient_id=p_returning,
                session_id=session_id,
                room_id=room_id,
                practitioner_id=prac_id,
            ),
        )
        == VisitType.RETURN_VISIT
    )
    # 已有歷史鎖定快照（例如當時為初診完診）不可因日後變成複診而竄改歷史紀錄
    assert (
        await policy.classify(
            dummy_session,
            VisitTypeContext(
                clinic_id=clinic_id,
                patient_id=p_returning,
                session_id=session_id,
                room_id=room_id,
                practitioner_id=prac_id,
                existing_snapshot=VisitType.FIRST_VISIT,
            ),
        )
        == VisitType.FIRST_VISIT
    )


# 測試原因／保護點（02_03/D-04）：驗證 RescheduleTargetPolicy 預設放行任意 OPEN 診次（含跨醫師／跨日期），並明確擋掉非 OPEN（SUSPENDING/SUSPENDED/CLOSED_FOR_NEW）目標診次。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-04
def test_allow_any_open_session_reschedule_policy() -> None:
    policy = AllowAnyOpenSessionReschedulePolicy()
    today = today_taipei()
    source = _make_session_dto(session_date=today)
    open_target = _make_session_dto(session_date=today + timedelta(days=1))

    policy.validate_target(
        RescheduleTargetContext(
            source_session=source,
            target_session=open_target,
        )
    )

    for closed_status in (
        SessionStatus.SUSPENDING,
        SessionStatus.SUSPENDED,
        SessionStatus.CLOSED_FOR_NEW,
    ):
        with pytest.raises(BusinessException) as exc_info:
            policy.validate_target(
                RescheduleTargetContext(
                    source_session=source,
                    target_session=_make_session_dto(
                        session_date=today + timedelta(days=1), status=closed_status
                    ),
                )
            )
        assert exc_info.value.status_code == 409
        assert exc_info.value.code == ErrorCode.REGISTRATION_SESSION_NOT_OPEN
