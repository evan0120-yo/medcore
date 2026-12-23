import json
from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from medhub_api.common.enums.app_env import AppEnv
from medhub_api.common.enums.locale import Locale
from medhub_api.common.utils.guardrails import ensure_non_production_env

_DEV_DEFAULT_CREDENTIAL_HASH_SECRET = "dev-only-medhub-credential-hmac-secret-change-in-prod"


class Settings(BaseSettings):
    """MedHub 後端強型別環境設定（內建正式環境安全守門，對齊 01_01/D-16、01_02/D-03、D-05、D-08）。"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: AppEnv = AppEnv.DEVELOPMENT
    api_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://medhub:medhub@localhost:5432/medhub"
    redis_url: str = "redis://localhost:6379/0"
    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:5174"]
    )
    auto_seed_enabled: bool = False

    # Session 與 Cookie 安全設定（對齊 01_02/D-03、D-04）
    session_cookie_name: str = "medhub_session"
    session_ttl_seconds: int = 1_209_600  # 14 天絕對過期上限（不做閒置自動登出）
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # 員工卡 HMAC-SHA256 雜湊密鑰與 E6 緊急救援窗（對齊 01_02/D-05、D-15）
    credential_hash_secret: str = _DEV_DEFAULT_CREDENTIAL_HASH_SECRET
    rescue_password_window_hours: int = 24

    # 部署初始化首位平台管理員與預設單診所（對齊 01_02/D-08）
    bootstrap_platform_admin_email: str = "platform@medhub.local"
    bootstrap_platform_admin_password: str = ""
    bootstrap_platform_admin_name: str = "Platform Admin"
    bootstrap_default_clinic_name: str = "MedHub Demo Clinic"
    bootstrap_default_clinic_locale: Locale = Locale.ZH_TW

    @field_validator("database_url", mode="before")
    @classmethod
    def _normalize_database_url(cls, value: object) -> object:
        # 確保無論外部傳入裸 postgresql:// 或 postgres://，一律標準化為 psycopg v3 驅動
        if isinstance(value, str):
            if value.startswith("postgres://"):
                return f"postgresql+psycopg://{value.removeprefix('postgres://')}"
            if value.startswith("postgresql://"):
                return f"postgresql+psycopg://{value.removeprefix('postgresql://')}"
        return value

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> object:
        # 支援 JSON 陣列字串或逗號分隔字串，方便 Docker Compose 環境變數配置
        if isinstance(value, str):
            stripped = value.strip()
            if not stripped:
                return []
            if stripped.startswith("["):
                parsed: object = json.loads(stripped)
                return parsed
            return [origin.strip() for origin in stripped.split(",") if origin.strip()]
        return value

    @model_validator(mode="after")
    def _validate_production_guardrails(self) -> "Settings":
        # 1. 正式環境啟動階段直接拒絕開啟 AUTO_SEED_ENABLED，防誤灌開發資料
        if self.auto_seed_enabled:
            try:
                ensure_non_production_env(self.app_env, "AUTO_SEED_ENABLED 啟動自動 Seed")
            except RuntimeError as exc:
                raise ValueError(str(exc)) from exc

        # 2. 正式環境強制安全設定：Cookie 必須啟用 Secure，且憑證 HMAC 密鑰須 >= 32 字元非預設值
        if self.app_env == AppEnv.PRODUCTION:
            if not self.cookie_secure:
                raise ValueError(
                    "安全硬阻擋：APP_ENV=production 時強制要求 COOKIE_SECURE=True，禁止降級為非加密 Cookie。"
                )
            stripped_secret = self.credential_hash_secret.strip()
            if len(stripped_secret) < 32 or stripped_secret == _DEV_DEFAULT_CREDENTIAL_HASH_SECRET:
                raise ValueError(
                    "安全硬阻擋：APP_ENV=production 時必須設定至少 32 字元且非開發預設值之 CREDENTIAL_HASH_SECRET。"
                )

        if self.session_ttl_seconds <= 0:
            raise ValueError("SESSION_TTL_SECONDS 必須大於 0。")
        if self.rescue_password_window_hours <= 0:
            raise ValueError("RESCUE_PASSWORD_WINDOW_HOURS 必須大於 0。")

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """取得快取之全域 Settings 實例。"""
    return Settings()
