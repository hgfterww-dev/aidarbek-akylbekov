import hashlib
import json
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.deps import Ctx
from app.errors import AppError
from app.models import IdempotencyRecord

IdemKey = Annotated[
    str | None,
    Header(alias="Idempotency-Key", min_length=8, max_length=100, pattern=r"^[A-Za-z0-9._:-]+$"),
]


def payload_hash(command: str, payload: Any) -> str:
    raw = json.dumps(
        {"command": command, "payload": payload}, sort_keys=True, separators=(",", ":"), default=str
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def _find(db: Session, ctx: Ctx, key: str) -> IdempotencyRecord | None:
    return db.scalar(
        select(IdempotencyRecord).where(
            IdempotencyRecord.organization_id == ctx.organization_id,
            IdempotencyRecord.client_command_id == key,
        )
    )


def _replay(rec: IdempotencyRecord, h: str) -> JSONResponse:
    if rec.payload_hash != h:
        raise AppError(
            409, "idempotency_conflict", "Idempotency key was already used with a different payload"
        )
    return JSONResponse(rec.response, rec.status_code, headers={"Idempotent-Replay": "true"})


def idempotent(
    db: Session,
    ctx: Ctx,
    command: str,
    key: str | None,
    payload: Any,
    fn: Callable[[], BaseModel],
    status: int = 200,
) -> JSONResponse:
    """Run fn (which must not commit) once per (organization, key). Same key + same payload replays the stored
    response; a different payload gives 409. Concurrent duplicates are resolved by the unique constraint."""
    if key is None:
        body = fn().model_dump(mode="json")
        db.commit()
        return JSONResponse(body, status)
    h = payload_hash(command, payload)
    if rec := _find(db, ctx, key):
        return _replay(rec, h)
    try:
        body = fn().model_dump(mode="json")
        db.add(
            IdempotencyRecord(
                organization_id=ctx.organization_id,
                client_command_id=key,
                user_id=ctx.user.id,
                command=command,
                payload_hash=h,
                status_code=status,
                response=body,
            )
        )
        db.commit()
    except (IntegrityError, AppError):
        db.rollback()
        if rec := _find(db, ctx, key):
            return _replay(rec, h)
        raise
    return JSONResponse(body, status, headers={"Idempotent-Replay": "false"})
