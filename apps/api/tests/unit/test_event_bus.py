from medhub_api.common.events.event_bus import DomainEvent, InMemoryEventBus


# 測試原因／保護點：確保進程內 EventBus 可正確訂閱並依註冊順序非同步分派 DomainEvent，且不誤觸發其他事件型別，保護未來跨 Boundary 事件解耦基礎。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #3.6、§測試與驗收條件 #2.7
async def test_in_memory_event_bus_subscribe_and_publish_in_order() -> None:
    bus = InMemoryEventBus()
    received: list[str] = []

    async def first_handler(event: DomainEvent) -> None:
        received.append(f"first:{event.event_type}:{event.payload.get('id')}")

    async def second_handler(event: DomainEvent) -> None:
        received.append(f"second:{event.trace_id}")

    async def unrelated_handler(event: DomainEvent) -> None:
        received.append(f"unrelated:{event.event_type}")

    bus.subscribe("clinic.created", first_handler)
    bus.subscribe("clinic.created", second_handler)
    bus.subscribe("staff.disabled", unrelated_handler)

    event = DomainEvent(
        event_type="clinic.created",
        trace_id="req_1234567890abcdef",
        payload={"id": "c-01"},
    )
    await bus.publish(event)

    assert received == [
        "first:clinic.created:c-01",
        "second:req_1234567890abcdef",
    ]
