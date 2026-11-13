import uuid
from typing import Any, Protocol

from pydantic import BaseModel, Field
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.errors import AppError, not_found


class Tenant(Protocol):
    id: Any
    organization_id: Any


class PageParams(BaseModel):
    page: int = Field(1, ge=1, le=10_000)
    page_size: int = Field(20, ge=1, le=100)


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


def get_or_404[M: Tenant](db: Session, model: type[M], id: uuid.UUID, org_id: uuid.UUID, what: str) -> M:
    obj = db.get(model, id)
    if obj is None or obj.organization_id != org_id:
        raise not_found(what)
    return obj


def ref_or_422[M: Tenant](db: Session, model: type[M], id: uuid.UUID, org_id: uuid.UUID, field: str) -> M:
    obj = db.get(model, id)
    if obj is None or obj.organization_id != org_id:
        raise AppError(422, "invalid_reference", f"Unknown {field}", {"field": field})
    return obj


def paginate(db: Session, stmt: Select[Any], p: PageParams) -> tuple[list[Any], int]:
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = db.scalars(stmt.limit(p.page_size).offset((p.page - 1) * p.page_size)).all()
    return list(rows), total


def snapshot(obj: Any, fields: list[str]) -> dict[str, Any]:
    return {f: _plain(getattr(obj, f)) for f in fields}


def _plain(v: Any) -> Any:
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, list):
        return [_plain(x) for x in v]
    return str(v)


def like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
