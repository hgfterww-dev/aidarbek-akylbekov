import uuid
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Any

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, BaseModel, StringConstraints, model_validator
from sqlalchemy import Select, and_, case, exists, func, or_, select
from sqlalchemy.orm import Session

from app.api.catalog import may_use_property
from app.crud import Page, PageParams, like, ref_or_422
from app.deps import DB, Creator, Ctx, Member
from app.errors import AppError, not_found
from app.lifecycle import allowed_actions
from app.models import (
    Asset,
    AssetStatus,
    Assignment,
    AssignmentStatus,
    Estimate,
    Priority,
    Property,
    RequestStatus,
    Role,
    ServiceCategory,
    ServiceRequest,
    TechnicianProfile,
    User,
)
from app.security import audit, now
from app.sla import BUDGET_MINUTES, Calendar, SlaInfo, SlaState, load_calendar, schedule, sla_info

router = APIRouter(prefix="/requests", tags=["requests"])
Pg = Annotated[PageParams, Query()]


class Sort(StrEnum):
    NEWEST = "newest"
    OLDEST = "oldest"
    PRIORITY = "priority"
    DUE = "due"


class RequestIn(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=120)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=3000)]
    category_id: uuid.UUID
    property_id: uuid.UUID
    asset_id: uuid.UUID | None = None
    priority: Priority = Priority.NORMAL
    preferred_start_at: AwareDatetime | None = None
    preferred_end_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _window(self) -> "RequestIn":
        a, b = self.preferred_start_at, self.preferred_end_at
        if (a is None) != (b is None):
            raise ValueError("preferred_start_at and preferred_end_at must be given together")
        if a and b and b <= a:
            raise ValueError("preferred_end_at must be after preferred_start_at")
        return self


class Ref(BaseModel):
    id: uuid.UUID
    name: str


class SlaOut(BaseModel):
    budget_minutes: int
    due_at: datetime | None
    remaining_minutes: int
    state: SlaState
    paused: bool


class AssignmentOut(BaseModel):
    id: uuid.UUID
    technician_id: uuid.UUID
    technician_name: str
    start_at: datetime
    end_at: datetime
    status: AssignmentStatus


class RequestItem(BaseModel):
    id: uuid.UUID
    number: int
    title: str
    status: RequestStatus
    priority: Priority
    category: Ref
    property: Ref
    address: str
    technician: Ref | None
    created_at: datetime
    sla: SlaOut


class RequestDetail(RequestItem):
    description: str
    asset: Ref | None
    requester: Ref
    preferred_start_at: datetime | None
    preferred_end_at: datetime | None
    duplicate_of_id: uuid.UUID | None
    maintenance_plan_id: uuid.UUID | None
    occurrence_date: date | None
    assignment: AssignmentOut | None
    estimate_status: str | None
    estimate_total: int | None
    currency: str
    completed_at: datetime | None
    closed_at: datetime | None
    updated_at: datetime
    allowed_actions: list[str]


def visible(stmt: Select[Any], ctx: Ctx) -> Select[Any]:
    stmt = stmt.where(ServiceRequest.organization_id == ctx.organization_id)
    if ctx.role == Role.REQUESTER:
        return stmt.where(ServiceRequest.requester_id == ctx.user.id)
    if ctx.role == Role.TECHNICIAN:
        mine = (
            select(Assignment.id)
            .join(TechnicianProfile, TechnicianProfile.id == Assignment.technician_id)
            .where(
                Assignment.request_id == ServiceRequest.id,
                TechnicianProfile.user_id == ctx.user.id,
                Assignment.status.not_in([AssignmentStatus.DECLINED, AssignmentStatus.UNASSIGNED]),
            )
        )
        return stmt.where(exists(mine))
    return stmt


def sla_out(info: SlaInfo) -> SlaOut:
    return SlaOut(**info.__dict__)


def active_assignments(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[Assignment, str]]:
    rows = db.execute(
        select(Assignment, User.full_name)
        .join(TechnicianProfile, TechnicianProfile.id == Assignment.technician_id)
        .join(User, User.id == TechnicianProfile.user_id)
        .where(Assignment.request_id.in_(ids), Assignment.active)
    ).all()
    return {a.request_id: (a, name) for a, name in rows}


def build_items(db: Session, cal: Calendar, reqs: list[ServiceRequest]) -> list[RequestItem]:
    ids = [r.id for r in reqs]
    cats = {
        c.id: c
        for c in db.scalars(
            select(ServiceCategory).where(ServiceCategory.id.in_({r.category_id for r in reqs}))
        )
    }
    props = {
        p.id: p for p in db.scalars(select(Property).where(Property.id.in_({r.property_id for r in reqs})))
    }
    assigned = active_assignments(db, ids)
    t = now()
    items = []
    for r in reqs:
        a = assigned.get(r.id)
        items.append(
            RequestItem(
                id=r.id,
                number=r.number,
                title=r.title,
                status=r.status,
                priority=r.priority,
                category=Ref(id=r.category_id, name=cats[r.category_id].name),
                property=Ref(id=r.property_id, name=props[r.property_id].name),
                address=props[r.property_id].address,
                technician=Ref(id=a[0].technician_id, name=a[1]) if a else None,
                created_at=r.created_at,
                sla=sla_out(sla_info(cal, r, t)),
            )
        )
    return items


@router.post("", status_code=201)
def create_request(body: RequestIn, ctx: Creator, db: DB) -> RequestDetail:
    org = ctx.organization_id
    cat = ref_or_422(db, ServiceCategory, body.category_id, org, "category_id")
    if not cat.is_enabled:
        raise AppError(422, "category_disabled", "Category is disabled", {"field": "category_id"})
    prop = ref_or_422(db, Property, body.property_id, org, "property_id")
    if not may_use_property(db, ctx, prop.id):
        raise AppError(
            422,
            "property_not_allowed",
            "You are not authorized to file requests for this property",
            {"field": "property_id"},
        )
    if not prop.is_active:
        raise AppError(422, "invalid_reference", "Property is not active", {"field": "property_id"})
    if body.asset_id:
        asset = ref_or_422(db, Asset, body.asset_id, org, "asset_id")
        if asset.property_id != prop.id:
            raise AppError(
                422, "invalid_reference", "Asset does not belong to the property", {"field": "asset_id"}
            )
        if asset.status == AssetStatus.RETIRED:
            raise AppError(422, "asset_retired", "Asset is retired", {"field": "asset_id"})
    t = now()
    req = ServiceRequest(
        organization_id=org,
        requester_id=ctx.user.id,
        sla_budget_minutes=BUDGET_MINUTES[body.priority],
        sla_consumed_minutes=0,
        created_at=t,
        updated_at=t,
        **body.model_dump(),
    )
    schedule(load_calendar(db, org), req, t)
    db.add(req)
    db.flush()
    audit(
        db,
        "request.created",
        "service_request",
        req.id,
        organization_id=org,
        actor_id=ctx.user.id,
        after={"status": RequestStatus.SUBMITTED.value, "priority": body.priority.value, "title": body.title},
    )
    db.commit()
    return detail(db, ctx, req)


@router.get("")
def list_requests(
    ctx: Member,
    db: DB,
    p: Pg,
    q: Annotated[str | None, Query(max_length=100)] = None,
    status: Annotated[list[RequestStatus] | None, Query()] = None,
    priority: Annotated[list[Priority] | None, Query()] = None,
    category_id: uuid.UUID | None = None,
    property_id: uuid.UUID | None = None,
    technician_id: uuid.UUID | None = None,
    sla_state: SlaState | None = None,
    created_from: AwareDatetime | None = None,
    created_to: AwareDatetime | None = None,
    sort: Sort = Sort.NEWEST,
) -> Page[RequestItem]:
    R = ServiceRequest
    stmt = visible(select(R), ctx)
    if q := (q or "").strip():
        conds = [
            R.title.ilike(like(q)),
            R.property_id.in_(select(Property.id).where(Property.address.ilike(like(q)))),
        ]
        if q.lstrip("#").isdigit() and len(q) < 18:
            conds.append(R.number == int(q.lstrip("#")))
        stmt = stmt.where(or_(*conds))
    if status:
        stmt = stmt.where(R.status.in_(status))
    if priority:
        stmt = stmt.where(R.priority.in_(priority))
    if category_id:
        stmt = stmt.where(R.category_id == category_id)
    if property_id:
        stmt = stmt.where(R.property_id == property_id)
    if technician_id:
        stmt = stmt.where(
            exists(
                select(Assignment.id).where(
                    Assignment.request_id == R.id,
                    Assignment.technician_id == technician_id,
                    Assignment.active,
                )
            )
        )
    if created_from:
        stmt = stmt.where(R.created_at >= created_from)
    if created_to:
        stmt = stmt.where(R.created_at < created_to)
    if sla_state:
        ref = func.coalesce(R.completed_at, R.closed_at, func.now())
        stmt = stmt.where(
            {
                SlaState.OVERDUE: R.sla_due_at < ref,
                SlaState.AT_RISK: and_(R.sla_at_risk_at <= ref, R.sla_due_at >= ref),
                SlaState.ON_TRACK: R.sla_at_risk_at > ref,
            }[sla_state]
        )
    order = {
        Sort.NEWEST: [R.created_at.desc()],
        Sort.OLDEST: [R.created_at.asc()],
        Sort.PRIORITY: [case({"HIGH": 0, "NORMAL": 1, "LOW": 2}, value=R.priority), R.created_at.desc()],
        Sort.DUE: [R.sla_due_at.asc().nulls_last()],
    }[sort]
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    reqs = list(db.scalars(stmt.order_by(*order, R.id).limit(p.page_size).offset((p.page - 1) * p.page_size)))
    items = build_items(db, load_calendar(db, ctx.organization_id), reqs) if reqs else []
    return Page(items=items, total=total, page=p.page, page_size=p.page_size)


def detail(db: Session, ctx: Ctx, req: ServiceRequest) -> RequestDetail:
    item = build_items(db, load_calendar(db, ctx.organization_id), [req])[0]
    asset = db.get(Asset, req.asset_id) if req.asset_id else None
    requester = db.get_one(User, req.requester_id)
    a = active_assignments(db, [req.id]).get(req.id)
    est = db.scalar(
        select(Estimate).where(Estimate.request_id == req.id).order_by(Estimate.version.desc()).limit(1)
    )
    return RequestDetail(
        **item.model_dump(),
        description=req.description,
        asset=Ref(id=asset.id, name=f"{asset.code} · {asset.name}") if asset else None,
        requester=Ref(id=requester.id, name=requester.full_name),
        preferred_start_at=req.preferred_start_at,
        preferred_end_at=req.preferred_end_at,
        duplicate_of_id=req.duplicate_of_id,
        maintenance_plan_id=req.maintenance_plan_id,
        occurrence_date=req.occurrence_date,
        assignment=AssignmentOut(
            id=a[0].id,
            technician_id=a[0].technician_id,
            technician_name=a[1],
            start_at=a[0].start_at,
            end_at=a[0].end_at,
            status=a[0].status,
        )
        if a
        else None,
        estimate_status=est.status if est else None,
        estimate_total=est.total if est else None,
        currency="KGS",
        completed_at=req.completed_at,
        closed_at=req.closed_at,
        updated_at=req.updated_at,
        allowed_actions=allowed_actions(db, ctx, req),
    )


@router.get("/{request_id}")
def get_request(request_id: uuid.UUID, ctx: Member, db: DB) -> RequestDetail:
    req = db.scalar(visible(select(ServiceRequest), ctx).where(ServiceRequest.id == request_id))
    if req is None:
        raise not_found("Request")
    return detail(db, ctx, req)
