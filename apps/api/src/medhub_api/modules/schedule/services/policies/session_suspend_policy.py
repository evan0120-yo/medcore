"""診次停診遇看診中病患之可替換策略邊界（Strategy Boundary，對齊 02_03/D-03）。

架構導讀與跨期擴充理由（供後續工程師與 AI 掃碼快速掌握邊界意圖）：
1. 為什麼要切出獨立的 `SessionSuspendPolicy`，而不是把停診判斷寫死在 `SuspendSessionUseCase`？
   - 真實醫療現場中，醫師若看診到一半突發身體不適且臨時找不到代診，若系統硬性禁止停診，行政會被迫改按
     「結束診次（軟關機）」，導致後續已預約卻尚未到場的病患全被誤標為病人爽約（`NO_SHOW`），嚴重失真。
   - 反過來說，若診間內此刻仍有病患處於 `IN_CONSULTATION`（看診中），實體診間絕不能立刻釋放給其他醫師
     搶開（會發生實體撞房），因此需要 `SUSPENDING`（停診收尾中：外部顯示「看診完目前病患後停診」、
     既有 PG16 Partial `EXCLUDE USING gist WHERE status <> 'SUSPENDED'` 自動持續保護診間排他鎖），
     待最後一位看診中病患離診歸零後再由 `FinalizeSuspendingSessionUseCase` 自動收口轉 `SUSPENDED`。
   - 歷史已完成（`COMPLETED`）紀錄永不阻擋停診，也絕不被停診更動。
2. Phase 1 與 Phase 2+ 職責分界：
   - Phase 1（單一診所上線）：體驗從簡，不增設後台開關，預設掛載 `GracefulDrainSuspendPolicy`
     （有看診中病患時先回 409 請前端跳窗確認；確認後轉 `SUSPENDING`，無看診中直轉 `SUSPENDED`）。
   - Phase 2（多診所上雲／多業態後台系統）：不同診所（一般基層診所、醫美、牙科等）對「看診中能否停診」
     與收尾模式有不同內規，屆時將於診所後台開放停診模式開關（例如：嚴格阻擋看診中停診、優雅收尾
     `SUSPENDING`、或等候診區全看完才停診），只需依診所設定抽換本策略實作，核心 `UseCase` 與資料表零改寫。
"""

from dataclasses import dataclass
from typing import Protocol

from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.modules.schedule.enums.schedule_enums import SessionStatus
from medhub_api.modules.schedule.ports.session_registration_lifecycle_port import (
    SessionRegistrationCounts,
)


@dataclass(frozen=True, slots=True)
class SessionSuspendDecision:
    """停診策略判定結果：明確指定診次應轉入之目標狀態（SUSPENDED 或 SUSPENDING）。"""

    target_status: SessionStatus


class SessionSuspendPolicy(Protocol):
    """診次停診遇看診中病患策略介面（Phase 2 可依院方後台設定抽換實作，對齊 02_03/D-03）。"""

    def decide(
        self,
        *,
        counts: SessionRegistrationCounts,
        confirm_with_active_consultation: bool,
    ) -> SessionSuspendDecision: ...


class GracefulDrainSuspendPolicy:
    """Phase 1 預設停診策略：優雅停診收尾（看診中須二次確認轉 SUSPENDING，無看診中直轉 SUSPENDED）。

    設計原則（對齊 02_03/D-03）：
    - `completed_count > 0` 絕不阻擋停診，已完成病歷與看診紀錄原封不動。
    - `in_consultation_count > 0` 且未二次確認時，拋出 409 `SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION`
      並附完整計數 `details` 供前端跳出確認視窗。
    - 確認後轉入 `SUSPENDING` 續保實體診間排他鎖，直到看診中歸零再自動推進 `SUSPENDED`。
    """

    def decide(
        self,
        *,
        counts: SessionRegistrationCounts,
        confirm_with_active_consultation: bool,
    ) -> SessionSuspendDecision:
        if counts.in_consultation_count > 0:
            if not confirm_with_active_consultation:
                raise BusinessException(
                    code=ErrorCode.SCHEDULE_SESSION_HAS_ACTIVE_CONSULTATION,
                    message_key="errors.schedule.sessionHasActiveConsultation",
                    status_code=409,
                    details={
                        "inConsultationCount": counts.in_consultation_count,
                        "pendingRegistrationCount": counts.pending_unconsulted_count,
                        "completedCount": counts.completed_count,
                    },
                )
            return SessionSuspendDecision(target_status=SessionStatus.SUSPENDING)
        return SessionSuspendDecision(target_status=SessionStatus.SUSPENDED)
