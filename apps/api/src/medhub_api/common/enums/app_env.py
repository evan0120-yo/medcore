from enum import StrEnum


class AppEnv(StrEnum):
    """系統執行環境列舉。"""

    DEVELOPMENT = "development"
    TEST = "test"
    PRODUCTION = "production"
