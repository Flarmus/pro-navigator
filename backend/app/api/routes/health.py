from fastapi import APIRouter
from sqlalchemy import text

from app.api.deps import DbSession
from app.core.config import get_settings

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: DbSession) -> dict[str, str | bool]:
    db.execute(text("SELECT 1"))
    settings = get_settings()
    return {
        "status": "ok",
        "database": "ok",
        "llm": "openrouter" if settings.openrouter_api_key else "offline",
        # Экран входа показывает подсказку с демо-аккаунтом, только если демо-вход включён.
        "demo_login": settings.demo_login_enabled,
    }
