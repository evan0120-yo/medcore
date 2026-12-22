from collections import defaultdict
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class DomainEvent(BaseModel):
    """跨模組業務事件基底資料結構（第一期走進程內，未來可無痛接 Outbox / MQ，對齊 D-15）。"""

    event_id: UUID = Field(default_factory=uuid4)
    event_type: str
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    trace_id: str = ""
    payload: dict[str, object] = Field(default_factory=dict)


class EventHandler(Protocol):
    """事件訂閱處理器介面。"""

    async def __call__(self, event: DomainEvent) -> None: ...


class EventBus(Protocol):
    """事件匯流排抽象介面（UseCase 應於 UnitOfWork 成功提交後再呼叫 publish）。"""

    def subscribe(self, event_type: str, handler: EventHandler) -> None: ...

    async def publish(self, event: DomainEvent) -> None: ...


class InMemoryEventBus:
    """第一期進程內事件匯流排實作：依訂閱順序依序 await 分派。"""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        self._handlers[event_type].append(handler)

    async def publish(self, event: DomainEvent) -> None:
        for handler in list(self._handlers.get(event.event_type, [])):
            await handler(event)
