import pytest

from medhub_api.common.config import Settings
from medhub_api.common.enums.app_env import AppEnv
from medhub_api.scripts.seed_dev import DEMO_PATIENT_SPECS, DEMO_STAFF_SPECS, run_dev_seed
from tests.integration.auth_test_harness import (
    InMemoryClinicChartSequenceRepository,
    InMemoryClinicFieldSettingRepository,
    InMemoryClinicRepository,
    InMemoryClinicRoomRepository,
    InMemoryClinicSessionRepository,
    InMemoryDbState,
    InMemoryPatientAllergyRepository,
    InMemoryPatientRepository,
    InMemoryRegistrationRepository,
    InMemoryShiftTemplateRepository,
    InMemoryUnitOfWork,
    InMemoryUserCredentialRepository,
    InMemoryUserRepository,
    InMemoryUserRoleRepository,
)


# 測試原因／保護點：驗證正式環境（APP_ENV=production）呼叫 run_dev_seed 必立刻拋出 RuntimeError 硬阻擋，避免任何示範帳號、病人、排班或掛號資料污染真實醫療資料庫。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-06（對齊 02_01/D-11）
async def test_seed_dev_hard_blocks_production_env() -> None:
    prod_settings = Settings(
        app_env=AppEnv.PRODUCTION,
        auto_seed_enabled=False,
        cookie_secure=True,
        credential_hash_secret="prod-strong-hmac-secret-at-least-32-characters-ok",
    )
    with pytest.raises(RuntimeError, match="production"):
        await run_dev_seed(settings=prod_settings)


# 測試原因／保護點：確保 development / test 環境重複執行 seed_dev 具備完整冪等性，首次建立 7 位帳號、4 筆示範病人、預設 3 段班別、2 間示範診間、4 筆示範診次與 5 筆示範掛號，二次執行不重複建帳／不重耗病歷號／不重複建排班與掛號資料。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/02_掛號與候診/dev/pending/03_雙軌掛號原子改掛與排班連動/開發文件.md §開發與自測追蹤清單 T-06（對齊 TC-027、TC-030、TC-034、TC-038）
async def test_seed_dev_idempotent_in_dev_and_test_env() -> None:
    state = InMemoryDbState()
    uow = InMemoryUnitOfWork(state)
    clinic_repo = InMemoryClinicRepository(state)
    field_repo = InMemoryClinicFieldSettingRepository(state)
    user_repo = InMemoryUserRepository(state)
    role_repo = InMemoryUserRoleRepository(state)
    cred_repo = InMemoryUserCredentialRepository(state)
    chart_seq_repo = InMemoryClinicChartSequenceRepository(state)
    patient_repo = InMemoryPatientRepository(state)
    allergy_repo = InMemoryPatientAllergyRepository(state)
    room_repo = InMemoryClinicRoomRepository(state)
    shift_repo = InMemoryShiftTemplateRepository(state)
    session_repo = InMemoryClinicSessionRepository(state)
    registration_repo = InMemoryRegistrationRepository(state)

    dev_settings = Settings(app_env=AppEnv.DEVELOPMENT, auto_seed_enabled=True)
    test_settings = Settings(app_env=AppEnv.TEST, auto_seed_enabled=True)

    # 1. 首次於 development 環境執行：建立示範診所、欄位規則、帳號、病人、3 班別、2 診間、4 診次與 5 筆示範掛號
    first_summary = await run_dev_seed(
        settings=dev_settings,
        uow=uow,
        clinic_repo=clinic_repo,
        field_setting_repo=field_repo,
        user_repo=user_repo,
        role_repo=role_repo,
        credential_repo=cred_repo,
        chart_sequence_repo=chart_seq_repo,
        patient_repo=patient_repo,
        allergy_repo=allergy_repo,
        room_repo=room_repo,
        shift_template_repo=shift_repo,
        session_repo=session_repo,
        registration_repo=registration_repo,
    )
    assert first_summary.created_users == len(DEMO_STAFF_SPECS) == 7
    assert first_summary.existing_users == 0
    assert first_summary.created_badges == 7
    assert first_summary.created_patients == len(DEMO_PATIENT_SPECS) == 4
    assert first_summary.existing_patients == 0
    assert first_summary.created_shift_templates == 3
    assert first_summary.created_rooms == 2
    assert first_summary.created_sessions == 4
    assert first_summary.created_registrations == 5
    assert len(state.clinics) == 1
    assert len(state.clinic_field_settings) == 20
    assert len(state.users) == 7
    assert len(state.patients) == 4
    assert len(state.patient_allergies) == 2
    assert len(state.patient_allergy_logs) == 1
    assert len(state.shift_templates) == 3
    assert len(state.clinic_rooms) == 2
    assert len(state.clinic_sessions) == 4
    assert len(state.registrations) == 5

    # 2. 二次於 test 環境重複執行：完全冪等不新增重複紀錄、不重耗病歷號
    second_summary = await run_dev_seed(
        settings=test_settings,
        uow=uow,
        clinic_repo=clinic_repo,
        field_setting_repo=field_repo,
        user_repo=user_repo,
        role_repo=role_repo,
        credential_repo=cred_repo,
        chart_sequence_repo=chart_seq_repo,
        patient_repo=patient_repo,
        allergy_repo=allergy_repo,
        room_repo=room_repo,
        shift_template_repo=shift_repo,
        session_repo=session_repo,
        registration_repo=registration_repo,
    )
    assert second_summary.created_users == 0
    assert second_summary.existing_users == 7
    assert second_summary.created_badges == 0
    assert second_summary.created_patients == 0
    assert second_summary.existing_patients == 4
    assert second_summary.created_shift_templates == 0
    assert second_summary.created_rooms == 0
    assert second_summary.created_sessions == 0
    assert second_summary.created_registrations == 0
    assert len(state.patients) == 4
    assert state.clinic_chart_sequences[state.clinics[0].id] == 5
    assert len(state.clinic_rooms) == 2
    assert len(state.clinic_sessions) == 4
    assert len(state.registrations) == 5
