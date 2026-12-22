from enum import StrEnum


class Locale(StrEnum):
    """系統支援介面語系列舉（預設三語系，保留未來擴充空間）。"""

    EN = "en"
    ZH_TW = "zh-TW"
    ZH_CN = "zh-CN"
