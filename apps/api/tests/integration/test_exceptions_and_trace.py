from httpx import ASGITransport, AsyncClient
from pydantic import Field

from medhub_api.common.dto.base_dto import BaseDto
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from tests.conftest import build_test_app


class _SamplePayloadDto(BaseDto):
    """僅於測試中動態掛載路由使用之請求驗證 DTO（不污染正式 OpenAPI，對齊 D-10）。"""

    email: str = Field(min_length=5, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    age: int = Field(ge=0)


# 測試原因／保護點：驗證全域 Handler 攔截 FastAPI 預設 422 驗證錯誤並統一轉換為 400 Bad Request 與標準 ErrorResponseDto（含欄位明細與 traceId），防前後端錯誤格式分裂。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #3.4、§關鍵流程 #2、§測試與驗收條件 #2.3
async def test_validation_error_422_converted_to_standard_400() -> None:
    app = build_test_app()

    @app.post("/_test/validate")
    async def _validate_route(payload: _SamplePayloadDto) -> dict[str, object]:
        return payload.model_dump(by_alias=True)

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://testserver"
    ) as client:
        response = await client.post(
            "/_test/validate",
            json={"email": "bad", "age": -1},
            headers={"X-Request-Id": "req_custom_val_01"},
        )

    assert response.status_code == 400
    assert response.headers["x-trace-id"] == "req_custom_val_01"

    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["messageKey"] == "errors.common.validationFailed"
    assert body["traceId"] == "req_custom_val_01"
    assert isinstance(body["details"], list)
    fields = {item["field"] for item in body["details"]}
    assert fields == {"email", "age"}


# 測試原因／保護點：驗證 BusinessException 轉換為對應狀態碼與 ErrorResponseDto，且未預期 RuntimeError 統一遮罩為 500 INTERNAL_SERVER_ERROR（details=null），嚴防敏感堆疊外洩前端。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #3.4、§關鍵流程 #2、§測試與驗收條件 #2.4
async def test_business_exception_and_unhandled_500_masking() -> None:
    app = build_test_app()

    @app.get("/_test/business-error")
    async def _business_error_route() -> None:
        raise BusinessException(
            code=ErrorCode.RESOURCE_NOT_FOUND,
            message_key="errors.common.notFound",
            status_code=404,
            details={"resource": "clinic"},
        )

    @app.get("/_test/unhandled-error")
    async def _unhandled_error_route() -> None:
        raise RuntimeError("SENSITIVE_DB_PASSWORD_LEAK")

    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://testserver",
    ) as client:
        biz_resp = await client.get("/_test/business-error")
        err_resp = await client.get(
            "/_test/unhandled-error",
            headers={"X-Request-Id": "req_500_trace_01"},
        )

    assert biz_resp.status_code == 404
    biz_body = biz_resp.json()
    assert biz_body["code"] == "RESOURCE_NOT_FOUND"
    assert biz_body["messageKey"] == "errors.common.notFound"
    assert biz_body["details"] == {"resource": "clinic"}
    assert biz_body["traceId"] == biz_resp.headers["x-trace-id"]

    assert err_resp.status_code == 500
    assert err_resp.headers["x-trace-id"] == "req_500_trace_01"
    err_body = err_resp.json()
    assert err_body["code"] == "INTERNAL_SERVER_ERROR"
    assert err_body["messageKey"] == "errors.common.internalServerError"
    assert err_body["details"] is None
    assert err_body["traceId"] == "req_500_trace_01"
    assert "SENSITIVE_DB_PASSWORD_LEAK" not in err_resp.text


# 測試原因／保護點：驗證 TraceIdMiddleware 在帶合法 X-Request-Id 時沿用原值，於缺漏或帶非法字元／超長時自動生成 req_* 並回寫 X-Trace-Id，防止日誌注入污染。
# 開發文件出處：docs/prd/phase1_單一診所上線/done/01_診所底座與帳號權限/dev/done/01_專案骨架與全Docker基礎設施/開發文件.md §架構與模組設計 #3.4、§測試與驗收條件 #2.5
async def test_trace_id_passthrough_and_sanitized_generation() -> None:
    app = build_test_app()
    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. 合法 X-Request-Id 應原樣透傳
        valid_resp = await client.get(
            "/api/v1/health",
            headers={"X-Request-Id": "trace-abc_123.ok"},
        )
        # 2. 未帶 Header 應自動生成 req_<16hex>
        missing_resp = await client.get("/api/v1/health")
        # 3. 含非法字元（空白／斜線／超長）不可沿用，應改自動生成 req_<16hex>
        invalid_resp = await client.get(
            "/api/v1/health",
            headers={"X-Request-Id": "bad id/with spaces"},
        )
        too_long_resp = await client.get(
            "/api/v1/health",
            headers={"X-Request-Id": "a" * 65},
        )

    assert valid_resp.headers["x-trace-id"] == "trace-abc_123.ok"
    assert valid_resp.json()["traceId"] == "trace-abc_123.ok"

    assert missing_resp.headers["x-trace-id"].startswith("req_")
    assert len(missing_resp.headers["x-trace-id"]) == 20

    assert invalid_resp.headers["x-trace-id"].startswith("req_")
    assert invalid_resp.headers["x-trace-id"] != "bad id/with spaces"

    assert too_long_resp.headers["x-trace-id"].startswith("req_")
    assert len(too_long_resp.headers["x-trace-id"]) == 20
