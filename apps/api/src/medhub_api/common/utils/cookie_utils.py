from fastapi import Response

from medhub_api.common.config import Settings


def set_session_cookie(response: Response, *, settings: Settings, session_id: str) -> None:
    """依環境安全設定寫入 HttpOnly Session Cookie（對齊 01_02/D-03）。"""
    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_id,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


def clear_session_cookie(response: Response, *, settings: Settings) -> None:
    """以相符屬性清除 Session Cookie（對齊 01_02/D-23）。"""
    response.delete_cookie(
        key=settings.session_cookie_name,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
