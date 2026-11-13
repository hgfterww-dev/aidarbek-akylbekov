import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints
from sqlalchemy import ColumnElement, and_, case, func, select

from app.crud import get_or_404, ref_or_422, snapshot
from app.deps import DB, Ctx, Staff
from app.errors import AppError
from app.idempotency import IdemKey, idempotent
from app.jobs import escalate_overdue, generate_maintenance, next_occurrence, org_today
from app.models import (
    Asset,
    AssetStatus,
    MaintenancePlan,
    Priority,
    Recurrence,
    RequestStatus,
    ServiceCategory,
    ServiceRequest,
)
from app.security import audit, now

router = APIRouter(tags=["maintenance", "sla"])
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=100)]
Desc = Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=3000)]
PLAN_FIELDS = ["title", "description", "priority", "is_enabled"]


class PlanIn(BaseModel):
    asset_id: uuid.UUID
    category_id: uuid.UUID
    title: Title
    description: Desc
    priority: Priority = Priority.NORMAL
    first_date: date
    recurrence: Recurrence


class PlanPatch(BaseModel):
    title: Title | None = None
    description: Desc | None = None
    priority: Priority | None = None
    is_enabled: bool | None = None


class GeneratedOut(BaseModel):
    request_id: uuid.UUID
    number: int
    occurrence_date: date
    status: RequestStatus


class PlanOut(BaseModel):
    id: uuid.UUID
    asset_id: uuid.UUID
    category_id: uuid.UUID
    title: str
    description: str
    priority: Priority
    first_date: date
    recurrence: Recurrence
    is_enabled: bool
    next_occurrence: date | None
    generated: list[GeneratedOut]


class GenerateIn(BaseModel):
    as_of: date | None = None


class GenerateOut(BaseModel):
    as_of: date
    created_request_ids: list[uuid.UUID]
    already_existing: int
    skipped_plans: dict[str, str]


class EscalationOut(BaseModel):
    escalated_request_ids: list[uuid.UUID]


class SlaSummary(BaseModel):
    open_requests: int
    on_track: int
    at_risk: int
    overdue: int
    paused: int
    escalated_open: int


def plan_out(db: DB, p: MaintenancePlan) -> PlanOut:
    rows = db.execute(
        select(
            ServiceRequest.id, ServiceRequest.number, ServiceRequest.occurrence_date, ServiceRequest.status
        )
        .where(ServiceRequest.maintenance_plan_id == p.id)
        .order_by(ServiceRequest.occurrence_date.desc())
        .limit(200)
    ).all()
    generated = [
        GeneratedOut(request_id=rid, number=n, occurrence_date=d, status=st)
        for rid, n, d, st in rows
        if d is not None
    ]
    asset = db.get_one(Asset, p.asset_id)
    nxt = (
        next_occurrence(p, {g.occurrence_date for g in generated})
        if p.is_enabled and asset.status != AssetStatus.RETIRED
        else None
    )
    return PlanOut(
        id=p.id,
        asset_id=p.asset_id,
        category_id=p.category_id,
        title=p.title,
        description=p.description,
        priority=p.priority,
        first_date=p.first_date,
        recurrence=p.recurrence,
        is_enabled=p.is_enabled,
        next_occurrence=nxt,
        generated=generated,
    )


@router.get("/maintenance-plans")
def list_plans(ctx: Staff, db: DB, asset_id: uuid.UUID | None = None) -> list[PlanOut]:
    stmt = select(MaintenancePlan).where(MaintenancePlan.organization_id == ctx.organization_id)
    if asset_id:
        stmt = stmt.where(MaintenancePlan.asset_id == asset_id)
    return [plan_out(db, p) for p in db.scalars(stmt.order_by(MaintenancePlan.title).limit(200))]


@router.get("/maintenance-plans/{plan_id}")
def get_plan(plan_id: uuid.UUID, ctx: Staff, db: DB) -> PlanOut:
    return plan_out(db, get_or_404(db, MaintenancePlan, plan_id, ctx.organization_id, "Maintenance plan"))


@router.post("/maintenance-plans", status_code=201)
def create_plan(body: PlanIn, ctx: Staff, db: DB) -> PlanOut:
    asset = ref_or_422(db, Asset, body.asset_id, ctx.organization_id, "asset_id")
    if asset.status != AssetStatus.ACTIVE:
        raise AppError(
            422, "asset_not_active", "Plans can be created only for active assets", {"field": "asset_id"}
        )
    cat = ref_or_422(db, ServiceCategory, body.category_id, ctx.organization_id, "category_id")
    if not cat.is_enabled:
        raise AppError(422, "category_disabled", "Category is disabled", {"field": "category_id"})
    p = MaintenancePlan(organization_id=ctx.organization_id, created_by=ctx.user.id, **body.model_dump())
    db.add(p)
    db.flush()
    audit(
        db,
        "maintenance_plan.created",
        "maintenance_plan",
        p.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after=snapshot(p, [*PLAN_FIELDS, "first_date", "recurrence", "asset_id"]),
    )
    db.commit()
    return plan_out(db, p)


@router.patch("/maintenance-plans/{plan_id}")
def update_plan(plan_id: uuid.UUID, body: PlanPatch, ctx: Staff, db: DB) -> PlanOut:
    p = get_or_404(db, MaintenancePlan, plan_id, ctx.organization_id, "Maintenance plan")
    data = body.model_dump(exclude_unset=True, exclude_none=True)
    if data:
        before = snapshot(p, list(data))
        for k, v in data.items():
            setattr(p, k, v)
        audit(
            db,
            "maintenance_plan.updated",
            "maintenance_plan",
            p.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            before=before,
            after=snapshot(p, list(data)),
        )
        db.commit()
    return plan_out(db, p)


def run_generation(db: DB, ctx: Ctx, as_of: date) -> GenerateOut:
    r = generate_maintenance(db, as_of, ctx.organization_id, actor_id=ctx.user.id)
    return GenerateOut(
        as_of=as_of, created_request_ids=r.created, already_existing=r.existing, skipped_plans=r.skipped_plans
    )


@router.post("/maintenance-plans/generate", response_model=GenerateOut)
def generate(ctx: Staff, db: DB, body: GenerateIn | None = None, key: IdemKey = None) -> JSONResponse:
    as_of = (body.as_of if body else None) or org_today(db, ctx.organization_id)
    return idempotent(
        db,
        ctx,
        "maintenance.generate",
        key,
        {"as_of": as_of.isoformat()},
        lambda: run_generation(db, ctx, as_of),
    )


@router.post("/sla/escalations/run")
def run_escalation(ctx: Staff, db: DB) -> EscalationOut:
    return EscalationOut(escalated_request_ids=escalate_overdue(db, now(), ctx.organization_id))


@router.get("/sla/summary")
def sla_summary(ctx: Staff, db: DB) -> SlaSummary:
    R = ServiceRequest
    t = func.now()
    active = and_(R.sla_paused_at.is_(None), R.sla_due_at.is_not(None))

    def count(cond: ColumnElement[bool]) -> ColumnElement[int]:
        return func.count(case((cond, 1)))

    row = db.execute(
        select(
            func.count(),
            count(and_(active, R.sla_at_risk_at > t)),
            count(and_(active, R.sla_at_risk_at <= t, R.sla_due_at >= t)),
            count(and_(active, R.sla_due_at < t)),
            count(R.sla_paused_at.is_not(None)),
            count(R.escalated_at.is_not(None)),
        ).where(
            R.organization_id == ctx.organization_id,
            R.completed_at.is_(None),
            R.status.not_in([RequestStatus.COMPLETED, RequestStatus.CLOSED, RequestStatus.CANCELED]),
        )
    ).one()
    return SlaSummary(
        open_requests=row[0],
        on_track=row[1],
        at_risk=row[2],
        overdue=row[3],
        paused=row[4],
        escalated_open=row[5],
    )
