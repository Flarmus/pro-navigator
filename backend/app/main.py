from collections.abc import Awaitable, Callable

from fastapi import APIRouter, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    account,
    admin,
    assistant,
    auth,
    counselor,
    diagnostics,
    graph,
    health,
    partner,
    routes,
)
from app.core import audit
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        description=(
            "ИИ-сервис, который превращает результаты профориентационной диагностики "
            "в персональные проверяемые маршруты к профессии в Свердловской области."
        ),
        version="0.1.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def audit_context(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Адрес клиента и путь запроса для журнала доступа."""
        token = audit.current_request.set(
            audit.RequestInfo(
                ip=request.client.host if request.client else None,
                method=request.method,
                path=request.url.path,
            )
        )
        try:
            return await call_next(request)
        finally:
            audit.current_request.reset(token)

    api = APIRouter(prefix="/api")
    api.include_router(health.router)
    api.include_router(auth.router)
    api.include_router(graph.router)
    api.include_router(diagnostics.router)
    api.include_router(routes.router)
    api.include_router(assistant.router)
    api.include_router(counselor.router)
    api.include_router(partner.router)
    api.include_router(partner.moderation)
    api.include_router(admin.router)
    api.include_router(admin.audit_router)
    api.include_router(admin.users_router)
    api.include_router(account.router)
    app.include_router(api)
    return app


app = create_app()
