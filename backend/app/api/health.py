from fastapi import APIRouter
from sqlalchemy import text

from app.db import engine
from app.errors import AppError

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready")
def ready() -> dict[str, str]:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        raise AppError(503, "not_ready", "Database is unavailable") from exc
    return {"status": "ok"}
