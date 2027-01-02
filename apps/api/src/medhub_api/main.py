from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from medhub_api.common.config import Settings, get_settings
from medhub_api.common.db.engine import create_db_engine, create_session_factory
from medhub_api.common.db.unit_of_work import UnitOfWork
from medhub_api.common.events.event_bus import InMemoryEventBus
from medhub_api.common.exceptions.handlers import register_exception_handlers
from medhub_api.common.middleware.csrf_header import CsrfHeaderMiddleware
from medhub_api.common.middleware.trace_id import TraceIdMiddleware
from medhub_api.common.redis.client import close_redis_client, create_redis_client
from medhub_api.modules.audit.controllers.audit_controller import router as audit_router
from medhub_api.modules.auth.controllers.auth_controller import router as auth_router
from medhub_api.modules.auth.controllers.profile_controller import router as profile_router
from medhub_api.modules.clinic.controllers.clinic_controller import router as clinic_router
from medhub_api.modules.health.controllers.health_controller import router as health_router
from medhub_api.modules.patient.controllers.patient_controller import router as patient_router
from medhub_api.modules.platform.controllers.platform_controller import router as platform_router
from medhub_api.modules.registration.controllers.registration_controller import (
    router as registration_router,
)
from medhub_api.modules.registration.ports.registration_session_lifecycle_adapter import (
    create_registration_session_lifecycle_port,
)
from medhub_api.modules.schedule.controllers.schedule_controller import router as schedule_router
from medhub_api.modules.staff.controllers.staff_controller import router as staff_router


def create_app(settings: Settings | None = None) -> FastAPI:
    """FastAPI 應用程式工廠：初始化 lifespan（DB／Redis）、CORS、CSRF、TraceId、Port 注入與業務路由。"""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
        engine = create_db_engine(resolved_settings.database_url)
        session_factory = create_session_factory(engine)
        redis_client = create_redis_client(resolved_settings.redis_url)

        application.state.settings = resolved_settings
        application.state.engine = engine
        application.state.uow = UnitOfWork(session_factory)
        application.state.redis = redis_client
        application.state.event_bus = InMemoryEventBus()
        try:
            yield
        finally:
            await close_redis_client(redis_client)
            await engine.dispose()

    application = FastAPI(
        title="MedHub API",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings
    # 依賴反轉 Port 啟動即注入 app.state（避開測試清除 dependency_overrides 誤傷，維持 schedule 零匯入 registration，對齊 02_03/D-01）
    application.state.session_registration_lifecycle_port = (
        create_registration_session_lifecycle_port()
    )

    # 中介軟體註冊順序（後加入者包在外層）：TraceIdMiddleware（最外）→ CORSMiddleware → CsrfHeaderMiddleware（最內）
    # 確保即便 CSRF 攔截 403，外層仍會附上 CORS Header 與 X-Trace-Id
    application.add_middleware(CsrfHeaderMiddleware, api_prefix=resolved_settings.api_prefix)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Trace-Id"],
    )
    application.add_middleware(TraceIdMiddleware)

    register_exception_handlers(application)
    application.include_router(health_router, prefix=resolved_settings.api_prefix)
    application.include_router(auth_router, prefix=resolved_settings.api_prefix)
    application.include_router(profile_router, prefix=resolved_settings.api_prefix)
    application.include_router(platform_router, prefix=resolved_settings.api_prefix)
    application.include_router(audit_router, prefix=resolved_settings.api_prefix)
    application.include_router(clinic_router, prefix=resolved_settings.api_prefix)
    application.include_router(staff_router, prefix=resolved_settings.api_prefix)
    application.include_router(patient_router, prefix=resolved_settings.api_prefix)
    application.include_router(schedule_router, prefix=resolved_settings.api_prefix)
    application.include_router(registration_router, prefix=resolved_settings.api_prefix)

    return application


app = create_app()
