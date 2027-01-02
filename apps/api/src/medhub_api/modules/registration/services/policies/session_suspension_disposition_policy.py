"""診次停診後未進診間病患處置策略邊界（Strategy Boundary，對齊 02_03/D-04）。

架構導讀與跨期擴充理由（供後續工程師與 AI 掃碼快速掌握邊界意圖）：
1. 為什麼要切開「診次停診」與「停診後未進診間病患處置」？
   - 一般基層健保診所（Phase 1）停診時，櫃檯多半把所有尚未進入診間的病患（`BOOKED`、`CHECKED_IN`、`SKIPPED`）
     統一標為 `SUSPENDED_PENDING_RESCHEDULE` 並產出待改約聯絡清單，由櫃檯逐一聯絡轉掛當日他醫或他日門診。
   - 然而進入 Phase 2（多診所上雲／多業態）後，醫美診所或指定名醫自費門診對停診病患的處置截然不同
     （例如依「指定醫師」規則區分是否允許當日自動改派同院他醫、或須發出改約確認通知事件與專屬退款／留額規則）。
   - 將此段邏輯獨立為 `SessionSuspensionDispositionPolicy`，使 Phase 1 介面保持極簡、Phase 2 僅需於診所後台
     加開關並抽換策略類別即可擴充，無須修改 `SuspendSessionUseCase` 或 `RegistrationRepository`。
2. 不可動搖之臨床底線：
   - 任何策略實作皆絕不可更動 `COMPLETED`（已完成歷史紀錄）與 `IN_CONSULTATION`（正在診間看診中之病患）。
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from medhub_api.modules.registration.enums.registration_enums import SUSPEND_ELIGIBLE_STATUS_VALUES
from medhub_api.modules.registration.models.registration_model import RegistrationModel


@dataclass(frozen=True, slots=True)
class SuspensionDispositionPlan:
    """停診處置策略產出之執行計畫（Phase 1 聚焦轉待改約清單；Phase 2 可擴充自動轉掛／通知指令）。"""

    to_mark_pending_reschedule: tuple[RegistrationModel, ...]


class SessionSuspensionDispositionPolicy(Protocol):
    """診次停診後未進診間病患處置策略介面（Phase 2 後台可依業態抽換，對齊 02_03/D-04）。"""

    def plan(
        self,
        *,
        candidate_registrations: Sequence[RegistrationModel],
    ) -> SuspensionDispositionPlan: ...


class SuspendToPendingReschedulePolicy:
    """Phase 1 預設停診處置策略：將所有未進診間之有效掛號（BOOKED/CHECKED_IN/SKIPPED）轉為 SUSPENDED_PENDING_RESCHEDULE。

    說明：
    - 嚴格過濾僅處理未進診間狀態，確保 `COMPLETED` 與 `IN_CONSULTATION` 絕不受影響（守死 E6 與 D-03/D-04）。
    - Phase 2 醫美／專科診所可抽換為依指定醫師或通知渠道分類之策略實作。
    """

    def plan(
        self,
        *,
        candidate_registrations: Sequence[RegistrationModel],
    ) -> SuspensionDispositionPlan:
        eligible_statuses = set(SUSPEND_ELIGIBLE_STATUS_VALUES)
        targets = tuple(reg for reg in candidate_registrations if reg.status in eligible_statuses)
        return SuspensionDispositionPlan(to_mark_pending_reschedule=targets)
