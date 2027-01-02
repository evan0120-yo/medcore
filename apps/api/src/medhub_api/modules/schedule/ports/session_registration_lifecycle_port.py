from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class SessionRegistrationCounts:
    """單一診次當下掛號分布統計（供代診連動計數與停診策略決策使用，對齊 02_03/D-01、D-02、D-03）。"""

    in_consultation_count: int
    pending_unconsulted_count: int
    completed_count: int


@dataclass(frozen=True, slots=True)
class SessionSuspensionDispositionResult:
    """診次停診時委由 registration 模組執行未進診間病患處置後之摘要結果（對齊 02_03/D-04）。"""

    affected_registration_count: int


class SessionRegistrationLifecyclePort(Protocol):
    """排班模組呼叫掛號模組之依賴反轉抽象介面（Zero Circular Import DAG，對齊 02_03/D-01）。

    架構理由：
    - 系統嚴格維持單向模組相依 `registration -> schedule`，並由 `import-linter` 機器鎖死
      `schedule` 程式碼零匯入 `registration`。
    - 當排班端執行「整診代診統計」、「診次停診遇看診中檢查」或「停診同交易將未進診間掛號轉待改約」時，
      透過本 Protocol 反向委派給由 `main.py` 注入至 `app.state` 的實作（`RegistrationSessionLifecyclePortAdapter`），
      同時保有原 `/api/v1/schedule/*` 路由與同一筆 PostgreSQL 交易原子性。
    """

    async def get_session_registration_counts(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> SessionRegistrationCounts: ...

    async def apply_session_suspension_disposition(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> SessionSuspensionDispositionResult: ...


class NoOpSessionRegistrationLifecyclePort:
    """未掛載掛號模組時之預設安全替身（確保排班模組可獨立單元測試與零耦合啟動，對齊 02_03/D-01）。"""

    async def get_session_registration_counts(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> SessionRegistrationCounts:
        _ = (session, clinic_id, session_id)
        return SessionRegistrationCounts(
            in_consultation_count=0,
            pending_unconsulted_count=0,
            completed_count=0,
        )

    async def apply_session_suspension_disposition(
        self,
        session: AsyncSession,
        *,
        clinic_id: UUID,
        session_id: UUID,
    ) -> SessionSuspensionDispositionResult:
        _ = (session, clinic_id, session_id)
        return SessionSuspensionDispositionResult(affected_registration_count=0)
