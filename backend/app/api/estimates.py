import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.crud import ref_or_422
from app.deps import DB, Ctx, Member, Staff
from app.errors import AppError, not_found
from app.idempotency import IdemKey, idempotent
from app.lifecycle import STAFF, S, active_assignment, notify, request_or_404, staff_ids, tech_user_id
from app.models import (
    Estimate,
    EstimateLine,
    EstimateStatus,
    InventoryItem,
    Role,
    ServiceRequest,
    User,
)
from app.security import audit, now
from app.sla import load_calendar, pause, resume

router = APIRouter(tags=["estimates"])
E = EstimateStatus
OPEN_REQUEST = {S.SUBMITTED, S.TRIAGED, S.SCHEDULED, S.ACCEPTED, S.IN_PROGRESS, S.BLOCKED, S.REOPENED}
SUBMITTED = [E.AWAITING_APPROVAL, E.APPROVED, E.REJECTED]
MAX_MONEY = 10**12


class LineIn(BaseModel):
    inventory_item_id: uuid.UUID | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    quantity: Annotated[int, Field(gt=0, le=1_000_000)]
    unit_price: Annotated[int | None, Field(ge=0, le=MAX_MONEY)] = None


class EstimateIn(BaseModel):
    labor_minutes: Annotated[int, Field(ge=0, le=100_000)]
    labor_rate: Annotated[int, Field(ge=0, le=MAX_MONEY, description="Tyiyn per hour")]
    lines: Annotated[list[LineIn], Field(max_length=50)] = []


class DecisionIn(BaseModel):
    version: Annotated[int, Field(ge=1, description="Version the requester reviewed")]


class RejectIn(DecisionIn):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]


class LineOut(BaseModel):
    id: uuid.UUID
    inventory_item_id: uuid.UUID | None
    description: str
    quantity: int
    unit_price: int
    line_total: int


class EstimateOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    version: int
    previous_id: uuid.UUID | None
    status: EstimateStatus
    labor_minutes: int
    labor_rate: int
    labor_total: int
    materials_total: int
    total: int
    currency: str
    lines: list[LineOut]
    created_at: datetime
    submitted_at: datetime | None
    decided_at: datetime | None
    decided_by: uuid.UUID | None
    decided_by_name: str | None
    rejection_reason: str | None


def labor_total(minutes: int, rate_per_hour: int) -> int:
    return (minutes * rate_per_hour + 30) // 60


def out(db: Session, e: Estimate) -> EstimateOut:
    lines = db.scalars(
        select(EstimateLine).where(EstimateLine.estimate_id == e.id).order_by(EstimateLine.position)
    )
    decider = db.get(User, e.decided_by) if e.decided_by else None
    return EstimateOut(
        id=e.id,
        request_id=e.request_id,
        version=e.version,
        previous_id=e.previous_id,
        status=e.status,
        labor_minutes=e.labor_minutes,
        labor_rate=e.labor_rate,
        labor_total=e.labor_total,
        materials_total=e.materials_total,
        total=e.total,
        currency=e.currency,
        lines=[
            LineOut(
                id=x.id,
                inventory_item_id=x.inventory_item_id,
                description=x.description,
                quantity=x.quantity,
                unit_price=x.unit_price,
                line_total=x.line_total,
            )
            for x in lines
        ],
        created_at=e.created_at,
        submitted_at=e.submitted_at,
        decided_at=e.decided_at,
        decided_by=e.decided_by,
        decided_by_name=decider.full_name if decider else None,
        rejection_reason=e.rejection_reason,
    )


def lock_request(db: Session, ctx: Ctx, request_id: uuid.UUID) -> ServiceRequest:
    req = request_or_404(db, ctx, request_id)
    locked = db.scalar(select(ServiceRequest).where(ServiceRequest.id == req.id).with_for_update())
    assert locked is not None
    return locked


def write_lines(db: Session, ctx: Ctx, e: Estimate, body: EstimateIn) -> None:
    materials = 0
    for pos, line in enumerate(body.lines):
        price = line.unit_price
        desc = line.description
        if line.inventory_item_id:
            item = ref_or_422(
                db, InventoryItem, line.inventory_item_id, ctx.organization_id, "inventory_item_id"
            )
            price = item.unit_price if price is None else price
            desc = desc or item.name
        if price is None or not desc:
            raise AppError(
                422, "invalid_line", "Lines without an inventory item need description and unit_price"
            )
        db.add(
            EstimateLine(
                organization_id=ctx.organization_id,
                estimate_id=e.id,
                inventory_item_id=line.inventory_item_id,
                description=desc,
                quantity=line.quantity,
                unit_price=price,
                line_total=line.quantity * price,
                position=pos,
            )
        )
        materials += line.quantity * price
    e.labor_minutes, e.labor_rate = body.labor_minutes, body.labor_rate
    e.labor_total = labor_total(body.labor_minutes, body.labor_rate)
    e.materials_total = materials
    e.total = e.labor_total + materials
    if e.total > MAX_MONEY:
        raise AppError(422, "total_too_large", "Estimate total is too large")


def estimate_or_404(db: Session, ctx: Ctx, estimate_id: uuid.UUID) -> Estimate:
    e = db.get(Estimate, estimate_id)
    if e is None or e.organization_id != ctx.organization_id:
        raise not_found("Estimate")
    request_or_404(db, ctx, e.request_id)
    if ctx.role not in STAFF and e.status == E.DRAFT:
        raise not_found("Estimate")
    return e


@router.get("/requests/{request_id}/estimates")
def list_estimates(request_id: uuid.UUID, ctx: Member, db: DB) -> list[EstimateOut]:
    req = request_or_404(db, ctx, request_id)
    stmt = select(Estimate).where(Estimate.request_id == req.id).order_by(Estimate.version)
    if ctx.role not in STAFF:
        stmt = stmt.where(Estimate.status != E.DRAFT)
    return [out(db, e) for e in db.scalars(stmt.limit(100))]


@router.get("/estimates/{estimate_id}")
def get_estimate(estimate_id: uuid.UUID, ctx: Member, db: DB) -> EstimateOut:
    return out(db, estimate_or_404(db, ctx, estimate_id))


@router.post("/requests/{request_id}/estimates", status_code=201, response_model=EstimateOut)
def create_estimate(
    request_id: uuid.UUID, body: EstimateIn, ctx: Staff, db: DB, key: IdemKey = None
) -> JSONResponse:
    def fn() -> EstimateOut:
        req = lock_request(db, ctx, request_id)
        if req.status not in OPEN_REQUEST:
            raise AppError(409, "invalid_state", f"Cannot estimate a request in status {req.status}")
        latest = db.scalar(
            select(Estimate).where(Estimate.request_id == req.id).order_by(Estimate.version.desc()).limit(1)
        )
        if latest and latest.status == E.DRAFT:
            raise AppError(409, "draft_exists", "Edit the existing draft instead", {"estimate_id": latest.id})
        e = Estimate(
            organization_id=ctx.organization_id,
            request_id=req.id,
            version=(latest.version if latest else 0) + 1,
            previous_id=latest.id if latest else None,
            status=E.DRAFT,
            labor_minutes=0,
            labor_rate=0,
            labor_total=0,
            materials_total=0,
            total=0,
            created_by=ctx.user.id,
        )
        db.add(e)
        db.flush()
        write_lines(db, ctx, e, body)
        db.flush()
        audit(
            db,
            "estimate.created",
            "estimate",
            e.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            after={"request_id": str(req.id), "version": e.version, "total": e.total},
        )
        return out(db, e)

    return idempotent(
        db,
        ctx,
        "estimate.create",
        key,
        {"request_id": str(request_id), **body.model_dump(mode="json")},
        fn,
        status=201,
    )


@router.put("/estimates/{estimate_id}")
def update_draft(estimate_id: uuid.UUID, body: EstimateIn, ctx: Staff, db: DB) -> EstimateOut:
    e = estimate_or_404(db, ctx, estimate_id)
    locked = db.scalar(select(Estimate).where(Estimate.id == e.id).with_for_update())
    if locked is None or locked.status != E.DRAFT:
        raise AppError(409, "estimate_immutable", "Only draft estimates can be edited")
    db.execute(delete(EstimateLine).where(EstimateLine.estimate_id == e.id))
    write_lines(db, ctx, locked, body)
    audit(
        db,
        "estimate.updated",
        "estimate",
        e.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after={"total": locked.total},
    )
    db.commit()
    return out(db, locked)


def set_status(
    db: Session, e: Estimate, expected: list[EstimateStatus], to: EstimateStatus, **values: object
) -> None:
    row = db.execute(
        update(Estimate)
        .where(Estimate.id == e.id, Estimate.status.in_(expected))
        .values(status=to, updated_at=func.now(), **values)
        .returning(Estimate.id)
    ).first()
    if row is None:
        db.refresh(e)
        raise AppError(
            409, "invalid_estimate_state", f"Estimate is {e.status}, expected one of {sorted(expected)}"
        )
    db.refresh(e)


@router.post("/estimates/{estimate_id}/submit", response_model=EstimateOut)
def submit(estimate_id: uuid.UUID, ctx: Staff, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn() -> EstimateOut:
        e = estimate_or_404(db, ctx, estimate_id)
        req = lock_request(db, ctx, e.request_id)
        if req.status not in OPEN_REQUEST:
            raise AppError(
                409, "invalid_state", f"Cannot submit an estimate for a request in status {req.status}"
            )
        t = now()
        set_status(db, e, [E.DRAFT], E.AWAITING_APPROVAL, submitted_at=t)
        superseded = db.scalars(
            update(Estimate)
            .where(Estimate.request_id == req.id, Estimate.id != e.id, Estimate.status.in_(SUBMITTED))
            .values(status=E.SUPERSEDED, updated_at=func.now())
            .returning(Estimate.id)
        ).all()
        paused = pause(load_calendar(db, ctx.organization_id), req, t)
        audit(
            db,
            "estimate.submitted",
            "estimate",
            e.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            after={
                "request_id": str(req.id),
                "version": e.version,
                "total": e.total,
                "superseded": [str(x) for x in superseded],
                "sla_paused": paused,
            },
        )
        notify(
            db,
            ctx.organization_id,
            [req.requester_id],
            "estimate.submitted",
            f"Estimate v{e.version} awaits your approval: {req.title}",
            req.id,
        )
        return out(db, e)

    return idempotent(db, ctx, "estimate.submit", key, {"estimate_id": str(estimate_id)}, fn)


@router.post("/estimates/{estimate_id}/withdraw", response_model=EstimateOut)
def withdraw(estimate_id: uuid.UUID, ctx: Staff, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn() -> EstimateOut:
        e = estimate_or_404(db, ctx, estimate_id)
        req = lock_request(db, ctx, e.request_id)
        set_status(db, e, [E.AWAITING_APPROVAL, E.REJECTED], E.SUPERSEDED)
        resumed = resume(load_calendar(db, ctx.organization_id), req, now())
        audit(
            db,
            "estimate.withdrawn",
            "estimate",
            e.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            after={"request_id": str(req.id), "version": e.version, "sla_resumed": resumed},
        )
        return out(db, e)

    return idempotent(db, ctx, "estimate.withdraw", key, {"estimate_id": str(estimate_id)}, fn)


def decide(
    db: Session, ctx: Ctx, estimate_id: uuid.UUID, version: int, approve: bool, reason: str | None
) -> EstimateOut:
    if ctx.role != Role.REQUESTER:
        raise AppError(403, "forbidden", "Only the requester can decide on an estimate")
    e = estimate_or_404(db, ctx, estimate_id)
    req = lock_request(db, ctx, e.request_id)
    if e.version != version:
        raise AppError(
            409,
            "estimate_version_mismatch",
            f"You reviewed version {version}, this is version {e.version}",
            {"current_version": e.version},
        )
    t = now()
    to = E.APPROVED if approve else E.REJECTED
    set_status(
        db, e, [E.AWAITING_APPROVAL], to, decided_at=t, decided_by=ctx.user.id, rejection_reason=reason
    )
    resumed = resume(load_calendar(db, ctx.organization_id), req, t)
    audit(
        db,
        f"estimate.{to.value.lower()}",
        "estimate",
        e.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        before={"status": E.AWAITING_APPROVAL.value},
        after={
            "request_id": str(req.id),
            "status": to.value,
            "version": e.version,
            "total": e.total,
            "reason": reason,
            "sla_resumed": resumed,
        },
    )
    recipients = staff_ids(db, ctx.organization_id)
    if a := active_assignment(db, req.id):
        recipients.append(tech_user_id(db, a.technician_id))
    notify(
        db,
        ctx.organization_id,
        recipients,
        f"estimate.{to.value.lower()}",
        f"Estimate v{e.version} {to.value.lower()}: {req.title}",
        req.id,
        reason or "",
    )
    return out(db, e)


@router.post("/estimates/{estimate_id}/approve", response_model=EstimateOut)
def approve(
    estimate_id: uuid.UUID, body: DecisionIn, ctx: Member, db: DB, key: IdemKey = None
) -> JSONResponse:
    return idempotent(
        db,
        ctx,
        "estimate.approve",
        key,
        {"estimate_id": str(estimate_id), **body.model_dump()},
        lambda: decide(db, ctx, estimate_id, body.version, True, None),
    )


@router.post("/estimates/{estimate_id}/reject", response_model=EstimateOut)
def reject(estimate_id: uuid.UUID, body: RejectIn, ctx: Member, db: DB, key: IdemKey = None) -> JSONResponse:
    return idempotent(
        db,
        ctx,
        "estimate.reject",
        key,
        {"estimate_id": str(estimate_id), **body.model_dump()},
        lambda: decide(db, ctx, estimate_id, body.version, False, body.reason),
    )
