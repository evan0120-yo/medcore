from enum import StrEnum


class OutpatientWorkflowMode(StrEnum):
    """診所門診狀態機高權限政策模式（對齊 02_01/D-09，未來大 Phase 3 可直接擴充多站模式）。"""

    STRICT_SEPARATED = "STRICT_SEPARATED"
    ALLOW_SKIP_CHECKIN = "ALLOW_SKIP_CHECKIN"
