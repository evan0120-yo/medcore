from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from medhub_api.common.dto.error_response_dto import ErrorResponseDto
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.middleware.trace_id import (
    TRACE_ID_HEADER,
    generate_trace_id,
    get_trace_id,
)

CSRF_HEADER_NAME = "X-Requested-With"
CSRF_HEADER_EXPECTED_VALUE = "MedHub"
_UNSAFE_HTTP_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


class CsrfHeaderMiddleware:
    """純 ASGI CSRF 自訂 Header 防護中介軟體（對齊 01_02/D-04）。

    針對 api_prefix 下之非安全 HTTP 方法（POST/PUT/PATCH/DELETE），強制要求請求攜帶
    X-Requested-With: MedHub，搭配 SameSite=Lax Cookie 與嚴格 CORS 白名單阻擋跨站請求偽造。
    """

    def __init__(self, app: ASGIApp, *, api_prefix: str = "/api/v1") -> None:
        self._app = app
        self._api_prefix = api_prefix.rstrip("/")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        method = str(scope.get("method", "GET")).upper()
        path = str(scope.get("path", ""))

        if method in _UNSAFE_HTTP_METHODS and path.startswith(f"{self._api_prefix}/"):
            headers = Headers(scope=scope)
            if headers.get(CSRF_HEADER_NAME) != CSRF_HEADER_EXPECTED_VALUE:
                trace_id = get_trace_id() or generate_trace_id()
                payload = ErrorResponseDto(
                    code=ErrorCode.CSRF_HEADER_MISSING,
                    message_key="errors.auth.csrfHeaderMissing",
                    details=None,
                    trace_id=trace_id,
                ).model_dump(mode="json", by_alias=True)
                response = JSONResponse(
                    status_code=403,
                    content=payload,
                    headers={TRACE_ID_HEADER: trace_id},
                )
                await response(scope, receive, send)
                return

        await self._app(scope, receive, send)
