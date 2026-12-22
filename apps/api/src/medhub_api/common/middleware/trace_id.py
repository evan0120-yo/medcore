import re
from contextvars import ContextVar
from uuid import uuid4

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER = "X-Request-Id"
TRACE_ID_HEADER = "X-Trace-Id"

# 僅允許 1~64 碼英數與 . _ -，防止外部帶入換行或非法字元污染後端日誌（對齊 D-03）
_VALID_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

_trace_id_var: ContextVar[str] = ContextVar("trace_id", default="")


def generate_trace_id() -> str:
    """產生標準格式請求追蹤編號：req_<16碼hex>。"""
    return f"req_{uuid4().hex[:16]}"


def get_trace_id() -> str:
    """讀取目前請求上下文之 trace_id。"""
    return _trace_id_var.get()


def resolve_incoming_trace_id(raw_request_id: str | None) -> str:
    """若 X-Request-Id 合法則沿用原值，否則自動產生新的 req_<16碼hex>。"""
    if raw_request_id is not None:
        candidate = raw_request_id.strip()
        if _VALID_REQUEST_ID_PATTERN.fullmatch(candidate):
            return candidate
    return generate_trace_id()


class TraceIdMiddleware:
    """純 ASGI Middleware：為每個 HTTP 請求綁定 trace_id 並固定回寫 X-Trace-Id Header（對齊 D-03）。"""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        trace_id = resolve_incoming_trace_id(headers.get(REQUEST_ID_HEADER))

        # 同時存入 contextvar 與 scope["state"]，確保未預期 500 冒泡至最外層 ServerErrorMiddleware 時仍可讀取
        state = scope.setdefault("state", {})
        if isinstance(state, dict):
            state["trace_id"] = trace_id

        token = _trace_id_var.set(trace_id)

        async def send_with_trace_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                response_headers = MutableHeaders(scope=message)
                response_headers[TRACE_ID_HEADER] = trace_id
            await send(message)

        try:
            await self._app(scope, receive, send_with_trace_id)
        finally:
            _trace_id_var.reset(token)
