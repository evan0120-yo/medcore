from medhub_api.common.enums.app_env import AppEnv


def ensure_non_production_env(app_env: AppEnv, action_name: str) -> None:
    """正式環境安全守門：強制阻擋在 APP_ENV=production 執行危險或僅限開發／測試之操作。"""
    if app_env == AppEnv.PRODUCTION:
        raise RuntimeError(
            f"安全硬阻擋：正式環境（APP_ENV=production）嚴禁執行「{action_name}」操作。"
        )
