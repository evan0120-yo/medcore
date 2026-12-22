import json
from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from medhub_api.common.enums.app_env import AppEnv
from medhub_api.common.utils.guardrails import ensure_non_production_env


class Settings(BaseSettings):
    """MedHub 後端強型別環境設定（內建正式環境安全守門）。"""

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
        # 正式環境啟動階段直接拒絕開啟 AUTO_SEED_ENABLED，防誤灌開發資料
        if self.auto_seed_enabled:
            try:
                ensure_non_production_env(self.app_env, "AUTO_SEED_ENABLED 啟動自動 Seed")
            except RuntimeError as exc:
                raise ValueError(str(exc)) from exc
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """取得快取之全域 Settings 實例。"""
    return Settings()
