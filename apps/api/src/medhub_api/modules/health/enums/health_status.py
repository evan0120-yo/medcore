from enum import StrEnum


class OverallHealthStatus(StrEnum):
    """系統整體健康狀態（全正常 ok / 任一相依異常 degraded）。"""

    OK = "ok"
    DEGRADED = "degraded"


class DependencyHealthStatus(StrEnum):
    """單一相依服務（PostgreSQL / Redis）健康狀態。"""

    UP = "up"
    DOWN = "down"
