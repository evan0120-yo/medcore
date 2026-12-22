from httpx import ASGITransport, AsyncClient

from tests.conftest import build_test_app


# 測試原因／保護點：驗證 GET /api/v1/health 完整走完四層架構，於 DB 與 Redis 皆正常時回傳 200 OK、camelCase JSON 與 X-Trace-Id Header，防健康檢查契約退化。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §API / 介面契約 #1、§關鍵流程 #1、§測試與驗收條件 #2.1
async def test_health_endpoint_returns_200_when_all_dependencies_up() -> None:
    app = build_test_app(db_should_fail=False, redis_should_fail=False)
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.headers["x-trace-id"].startswith("req_")

    body = response.json()
    assert body["status"] == "ok"
    assert body["environment"] == "test"
    assert body["services"] == {"database": "up", "redis": "up"}
    assert body["traceId"] == response.headers["x-trace-id"]
    assert "trace_id" not in body


# 測試原因／保護點：驗證 PostgreSQL 或 Redis 任一連線異常時，/api/v1/health 主動捕獲並回傳 503 degraded 與精確 down 明細，防止崩潰為不透明 500 破壞容器 Healthcheck。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §API / 介面契約 #1、§關鍵流程 #1、§測試與驗收條件 #2.2
async def test_health_endpoint_returns_503_degraded_when_dependency_fails() -> None:
    db_down_app = build_test_app(db_should_fail=True, redis_should_fail=False)
    async with AsyncClient(
        transport=ASGITransport(app=db_down_app), base_url="http://testserver"
    ) as client:
        db_resp = await client.get("/api/v1/health")

    assert db_resp.status_code == 503
    assert db_resp.json()["status"] == "degraded"
    assert db_resp.json()["services"] == {"database": "down", "redis": "up"}

    redis_down_app = build_test_app(db_should_fail=False, redis_should_fail=True)
    async with AsyncClient(
        transport=ASGITransport(app=redis_down_app), base_url="http://testserver"
    ) as client:
        redis_resp = await client.get("/api/v1/health")

    assert redis_resp.status_code == 503
    assert redis_resp.json()["status"] == "degraded"
    assert redis_resp.json()["services"] == {"database": "up", "redis": "down"}
