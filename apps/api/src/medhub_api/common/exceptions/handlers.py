import logging
from collections.abc import Sequence
from typing import cast

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from medhub_api.common.dto.error_response_dto import ErrorResponseDto, ValidationErrorItemDto
from medhub_api.common.enums.error_code import ErrorCode
from medhub_api.common.exceptions.business_exception import BusinessException
from medhub_api.common.middleware.trace_id import (
    TRACE_ID_HEADER,
    generate_trace_id,
    get_trace_id,
)

logger = logging.getLogger(__name__)


def _resolve_request_trace_id(request: Request) -> str:
    """優先取 contextvar，其次取 request.state（涵蓋 500 冒泡情境），最後保底生成。"""
    trace_id = get_trace_id()
    if trace_id:
        return trace_id

    state_trace_id = getattr(request.state, "trace_id", None)
    if isinstance(state_trace_id, str) and state_trace_id:
        return state_trace_id

    return generate_trace_id()


def _build_error_response(
    *,
    status_code: int,
    code: ErrorCode,
    message_key: str,
    trace_id: str,
    details: list[ValidationErrorItemDto] | dict[str, object] | None = None,
) -> JSONResponse:
    payload = ErrorResponseDto(
        code=code,
        message_key=message_key,
        details=details,
        trace_id=trace_id,
    ).model_dump(mode="json", by_alias=True)
    return JSONResponse(
        status_code=status_code,
        content=payload,
        headers={TRACE_ID_HEADER: trace_id},
    )


def _extract_validation_items(errors: Sequence[object]) -> list[ValidationErrorItemDto]:
    items: list[ValidationErrorItemDto] = []
    for raw_error in errors:
        if not isinstance(raw_error, dict):
            continue
        error_dict = cast(dict[str, object], raw_error)
        loc_raw = error_dict.get("loc", ())
        loc_parts = (
            [str(part) for part in cast(Sequence[object], loc_raw)]
            if isinstance(loc_raw, (list, tuple))
            else []
        )
        # 去掉 FastAPI 來源前綴（如 body / query / path），保留清晰欄位路徑
        if loc_parts and loc_parts[0] in {"body", "query", "path", "header", "cookie"}:
            loc_parts = loc_parts[1:]
        field_name = ".".join(loc_parts) if loc_parts else "request"
        reason = str(error_dict.get("msg", "Invalid value"))
        err_type = str(error_dict.get("type", "value_error"))
        items.append(ValidationErrorItemDto(field=field_name, reason=reason, type=err_type))
    return items


def register_exception_handlers(app: FastAPI) -> None:
    """註冊全域例外處理器（BusinessException、422 轉 400 與未預期 500 遮罩，對齊 D-07/D-08/D-09）。"""

    @app.exception_handler(BusinessException)
    async def business_exception_handler(request: Request, exc: BusinessException) -> JSONResponse:
        trace_id = _resolve_request_trace_id(request)
        return _build_error_response(
            status_code=exc.status_code,
            code=exc.code,
            message_key=exc.message_key,
            details=exc.details,
            trace_id=trace_id,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        trace_id = _resolve_request_trace_id(request)
        details = _extract_validation_items(exc.errors())
        return _build_error_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            code=ErrorCode.VALIDATION_ERROR,
            message_key="errors.common.validationFailed",
            details=details,
            trace_id=trace_id,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        trace_id = _resolve_request_trace_id(request)
        logger.exception("未預期伺服器例外 [trace_id=%s]: %s", trace_id, exc)
        return _build_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code=ErrorCode.INTERNAL_SERVER_ERROR,
            message_key="errors.common.internalServerError",
            details=None,
            trace_id=trace_id,
        )
