import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, update

from app.crud import ref_or_422
from app.deps import DB, Ctx, Member
from app.errors import AppError
from app.idempotency import idempotent
from app.lifecycle import S, active_assignment, is_assigned_tech, request_or_404
from app.models import InventoryItem, InventoryMovement, MaterialUsage
from app.security import audit

router = APIRouter(tags=["materials"])

CommandId = Annotated[str, Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9._:-]+$")]


class UsageIn(BaseModel):
    client_command_id: CommandId
    item_id: uuid.UUID
    quantity: Annotated[int, Field(gt=0, le=100_000)]


class UsageOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    item_id: uuid.UUID
    item_code: str
    item_name: str
    unit: str
    quantity: int
    unit_price_snapshot: int
    total: int
    currency: str = "KGS"
    client_command_id: str
    created_by: uuid.UUID | None
    created_at: datetime


class UsageCreatedOut(UsageOut):
    remaining_stock: int


def usage_out(u: MaterialUsage, item: InventoryItem) -> UsageOut:
    return UsageOut(
        id=u.id,
        request_id=u.request_id,
        item_id=u.item_id,
        item_code=item.code,
        item_name=item.name,
        unit=item.unit,
        quantity=u.quantity,
        unit_price_snapshot=u.unit_price_snapshot,
        total=u.total,
        client_command_id=u.client_command_id,
        created_by=u.created_by,
        created_at=u.created_at,
    )


def consume(db: DB, ctx: Ctx, request_id: uuid.UUID, body: UsageIn) -> UsageCreatedOut:
    req = request_or_404(db, ctx, request_id)
    if not is_assigned_tech(db, ctx, req.id):
        raise AppError(403, "forbidden", "Only the assigned technician can record material usage")
    if req.status != S.IN_PROGRESS:
        raise AppError(
            409,
            "invalid_state",
            "Materials can be recorded only while work is in progress",
            {"status": req.status},
        )
    item = ref_or_422(db, InventoryItem, body.item_id, ctx.organization_id, "item_id")
    if not item.is_active:
        raise AppError(422, "item_inactive", "Inventory item is inactive", {"field": "item_id"})
    row = db.execute(
        update(InventoryItem)
        .where(
            InventoryItem.id == item.id,
            InventoryItem.organization_id == ctx.organization_id,
            InventoryItem.quantity >= body.quantity,
        )
        .values(quantity=InventoryItem.quantity - body.quantity)
        .returning(InventoryItem.quantity, InventoryItem.unit_price)
    ).first()
    if row is None:
        db.refresh(item)
        raise AppError(
            409,
            "insufficient_stock",
            "Not enough stock for this item",
            {"available": item.quantity, "requested": body.quantity},
        )
    remaining, price = row
    a = active_assignment(db, req.id)
    u = MaterialUsage(
        organization_id=ctx.organization_id,
        request_id=req.id,
        item_id=item.id,
        technician_id=a.technician_id if a else None,
        quantity=body.quantity,
        unit_price_snapshot=price,
        total=body.quantity * price,
        client_command_id=body.client_command_id,
        created_by=ctx.user.id,
    )
    db.add(u)
    db.add(
        InventoryMovement(
            organization_id=ctx.organization_id,
            item_id=item.id,
            delta=-body.quantity,
            reason=f"Used on request #{req.number}",
            actor_id=ctx.user.id,
        )
    )
    db.flush()
    db.refresh(u)
    audit(
        db,
        "material.consumed",
        "material_usage",
        u.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after={
            "request_id": str(req.id),
            "item_id": str(item.id),
            "quantity": body.quantity,
            "unit_price_snapshot": price,
            "remaining_stock": remaining,
        },
    )
    return UsageCreatedOut(**usage_out(u, item).model_dump(), remaining_stock=remaining)


@router.post("/requests/{request_id}/materials", status_code=201, response_model=UsageCreatedOut)
def record_usage(request_id: uuid.UUID, body: UsageIn, ctx: Member, db: DB) -> JSONResponse:
    payload = {"request_id": str(request_id), "item_id": str(body.item_id), "quantity": body.quantity}
    return idempotent(
        db,
        ctx,
        "material.consume",
        body.client_command_id,
        payload,
        lambda: consume(db, ctx, request_id, body),
        status=201,
    )


@router.get("/requests/{request_id}/materials")
def list_usage(request_id: uuid.UUID, ctx: Member, db: DB) -> list[UsageOut]:
    req = request_or_404(db, ctx, request_id)
    rows = db.execute(
        select(MaterialUsage, InventoryItem)
        .join(InventoryItem, InventoryItem.id == MaterialUsage.item_id)
        .where(MaterialUsage.request_id == req.id)
        .order_by(MaterialUsage.created_at)
        .limit(500)
    ).all()
    return [usage_out(u, i) for u, i in rows]
