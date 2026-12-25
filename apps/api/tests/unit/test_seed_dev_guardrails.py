import pytest

from medhub_api.common.config import Settings
from medhub_api.common.enums.app_env import AppEnv
from medhub_api.scripts.seed_dev import DEMO_STAFF_SPECS, run_dev_seed
from tests.integration.auth_test_harness import (
    InMemoryClinicFieldSettingRepository,
    InMemoryClinicRepository,
    InMemoryDbState,
    InMemoryUnitOfWork,
    InMemoryUserCredentialRepository,
    InMemoryUserRepository,
    InMemoryUserRoleRepository,
)


# 測試原因／保護點：驗證正式環境（APP_ENV=production）呼叫 run_dev_seed 必立刻拋出 RuntimeError 硬阻擋，避免任何示範帳號污染真實醫療資料庫。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §關鍵流程 #5、§測試與驗收條件 #3（對齊 01_03/D-15）
async def test_seed_dev_hard_blocks_production_env() -> None:
    prod_settings = Settings(
        app_env=AppEnv.PRODUCTION,
        auto_seed_enabled=False,
        cookie_secure=True,
        credential_hash_secret="prod-strong-hmac-secret-at-least-32-characters-ok",
    )
    with pytest.raises(RuntimeError, match="production"):
        await run_dev_seed(settings=prod_settings)


# 測試原因／保護點：確保 development / test 環境重複執行 seed_dev 具備完整冪等性，首次建立 6 角色示範帳號、6 張員工卡與 10 列預設欄位規則，二次執行不重複建帳且不報錯。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/03_診所設定權限微調與員工管理/開發文件.md §關鍵流程 #5、§測試與驗收條件 #3（對齊 01_03/D-15）
async def test_seed_dev_idempotent_in_dev_and_test_env() -> None:
    state = InMemoryDbState()
    uow = InMemoryUnitOfWork(state)
    clinic_repo = InMemoryClinicRepository(state)
    field_repo = InMemoryClinicFieldSettingRepository(state)
    user_repo = InMemoryUserRepository(state)
    role_repo = InMemoryUserRoleRepository(state)
    cred_repo = InMemoryUserCredentialRepository(state)

    dev_settings = Settings(app_env=AppEnv.DEVELOPMENT, auto_seed_enabled=True)
    test_settings = Settings(app_env=AppEnv.TEST, auto_seed_enabled=True)

    # 1. 首次於 development 環境執行：建立示範診所、10 列欄位規則、6 位全角色帳號與 6 張員工卡
    first_summary = await run_dev_seed(
        settings=dev_settings,
        uow=uow,
        clinic_repo=clinic_repo,
        field_setting_repo=field_repo,
        user_repo=user_repo,
        role_repo=role_repo,
        credential_repo=cred_repo,
    )
    assert first_summary.created_users == len(DEMO_STAFF_SPECS) == 6
    assert first_summary.existing_users == 0
    assert first_summary.created_badges == 6
    assert len(state.clinics) == 1
    assert len(state.clinic_field_settings) == 10
    assert len(state.users) == 6
    assert len(state.user_credentials) == 6

    # 2. 二次於 test 環境重複執行：完全冪等不新增重複紀錄
    second_summary = await run_dev_seed(
        settings=test_settings,
        uow=uow,
        clinic_repo=clinic_repo,
        field_setting_repo=field_repo,
        user_repo=user_repo,
        role_repo=role_repo,
        credential_repo=cred_repo,
    )
    assert second_summary.created_users == 0
    assert second_summary.existing_users == 6
    assert second_summary.created_badges == 0
    assert len(state.users) == 6
    assert len(state.user_credentials) == 6
