import pytest
from pydantic import ValidationError

from medhub_api.common.config import Settings
from medhub_api.common.db.base import NAMING_CONVENTION, Base
from medhub_api.common.enums.app_env import AppEnv
from medhub_api.common.utils.guardrails import ensure_non_production_env
from medhub_api.scripts.reset_db import reset_database_and_redis
from medhub_api.scripts.seed_dev import run_dev_seed


# 測試原因／保護點：防止正式環境（APP_ENV=production）誤觸資料庫清空或自動 Seed 造成真實醫療資料毀損，同時確認 dev/test 可正常放行。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #3.1、§關鍵流程 #3、§測試與驗收條件 #2.6
async def test_production_env_hard_guardrails() -> None:
    with pytest.raises(RuntimeError, match="production"):
        ensure_non_production_env(AppEnv.PRODUCTION, "reset_db")

    # development 與 test 環境必須允許放行
    ensure_non_production_env(AppEnv.DEVELOPMENT, "reset_db")
    ensure_non_production_env(AppEnv.TEST, "seed_dev")

    # Settings 啟動階段若同時設為 production 與 auto_seed_enabled=True 必拒絕啟動
    with pytest.raises(ValidationError, match="production"):
        Settings(
            app_env=AppEnv.PRODUCTION,
            auto_seed_enabled=True,
            cookie_secure=True,
            credential_hash_secret="prod-strong-hmac-secret-at-least-32-characters-ok",
        )

    prod_settings = Settings(
        app_env=AppEnv.PRODUCTION,
        auto_seed_enabled=False,
        cookie_secure=True,
        credential_hash_secret="prod-strong-hmac-secret-at-least-32-characters-ok",
    )
    with pytest.raises(RuntimeError, match="production"):
        await reset_database_and_redis(settings=prod_settings)

    with pytest.raises(RuntimeError, match="production"):
        await run_dev_seed(settings=prod_settings)

    # test 環境執行 seed_dev 骨架應成功不報錯
    test_settings = Settings(app_env=AppEnv.TEST, auto_seed_enabled=True)
    await run_dev_seed(settings=test_settings)


# 測試原因／保護點：驗證正式環境（APP_ENV=production）未設滿 32 字元非預設 CREDENTIAL_HASH_SECRET 或關閉 COOKIE_SECURE 時直接拒絕啟動，防止正式站點降級裸奔。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/pending/02_身分認證權限與安全稽核/開發文件.md §測試與驗收條件 #2.6
def test_production_auth_security_guardrails() -> None:
    # 1. production 環境關閉 cookie_secure 必須直接報錯
    with pytest.raises(ValidationError, match="COOKIE_SECURE"):
        Settings(
            app_env=AppEnv.PRODUCTION,
            cookie_secure=False,
            credential_hash_secret="prod-strong-hmac-secret-at-least-32-characters-ok",
        )

    # 2. production 環境沿用開發預設密鑰或長度不足 32 字元必須直接報錯
    with pytest.raises(ValidationError, match="CREDENTIAL_HASH_SECRET"):
        Settings(
            app_env=AppEnv.PRODUCTION,
            cookie_secure=True,
        )

    with pytest.raises(ValidationError, match="CREDENTIAL_HASH_SECRET"):
        Settings(
            app_env=AppEnv.PRODUCTION,
            cookie_secure=True,
            credential_hash_secret="too-short-secret",
        )

    # 3. 完整配置合法正式安全設定應正常通過
    valid_prod = Settings(
        app_env=AppEnv.PRODUCTION,
        cookie_secure=True,
        credential_hash_secret="prod-strong-hmac-secret-at-least-32-characters-ok",
    )
    assert valid_prod.cookie_secure is True


# 測試原因／保護點：確保裸 postgresql:// URL 自動標準化為 psycopg v3 驅動，且 SQLAlchemy Base.metadata 保留統一約束命名規則，防未來 Alembic 遷移異常。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #3.1、#3.2
def test_settings_database_url_normalization_and_naming_convention() -> None:
    settings = Settings(database_url="postgresql://medhub:medhub@db:5432/medhub")
    assert settings.database_url == "postgresql+psycopg://medhub:medhub@db:5432/medhub"

    convention_map: dict[str, object] = dict(Base.metadata.naming_convention)
    for key in ("ix", "uq", "ck", "fk", "pk"):
        assert key in NAMING_CONVENTION
        assert convention_map.get(key) == NAMING_CONVENTION[key]
