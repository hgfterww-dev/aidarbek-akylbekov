import uuid
from datetime import date, datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import exists, select

from app.api.catalog import AssetOut
from app.api.notes import FileOut, file_out, hidden_from
from app.api.requests import RequestItem, build_items, visible
from app.crud import get_or_404
from app.deps import DB, Member
from app.errors import AppError
from app.jobs import next_occurrence
from app.lifecycle import STAFF
from app.models import (
    Asset,
    AssetServiceHistory,
    AssetStatus,
    Assignment,
    AssignmentStatus,
    EvidenceFile,
    InventoryItem,
    MaintenancePlan,
    MaterialUsage,
    Property,
    RequestStatus,
    Role,
    ServiceRequest,
    TechnicianProfile,
    User,
)
from app.sla import load_calendar

router = APIRouter(tags=["catalog"])

CLOSED = (RequestStatus.COMPLETED, RequestStatus.CLOSED, RequestStatus.CANCELED)


class PropertyRef(BaseModel):
    id: uuid.UUID
    name: str
    address: str


class MaterialLine(BaseModel):
    item_code: str
    item_name: str
    unit: str
    quantity: int
    total: int


class ServiceEntry(BaseModel):
    request_id: uuid.UUID
    number: int
    title: str
    status: RequestStatus
    serviced_at: datetime
    technician_name: str | None
    outcome: str
    materials: list[MaterialLine]
    materials_total: int
    attachments: list[FileOut]


class NextMaintenance(BaseModel):
    plan_id: uuid.UUID
    title: str
    occurrence_date: date


class AssetHistoryOut(BaseModel):
    asset: AssetOut
    property: PropertyRef
    open_requests: list[RequestItem]
    requests: list[RequestItem]
    last_completed: ServiceEntry | None
    next_maintenance: NextMaintenance | None
    history: list[ServiceEntry]
    currency: str = "KGS"


@router.get("/assets/{asset_id}/history")
def asset_history(asset_id: uuid.UUID, ctx: Member, db: DB) -> AssetHistoryOut:
    """Service history, open work, last service and next planned maintenance of an asset (ASSET-04/05).
    Staff see everything; a technician only assets of jobs they were assigned to; requesters are refused."""
    asset = get_or_404(db, Asset, asset_id, ctx.organization_id, "Asset")
    if ctx.role == Role.REQUESTER:
        raise AppError(403, "forbidden", "Role is not allowed to view asset history")
    if ctx.role == Role.TECHNICIAN and not db.scalar(
        select(
            exists()
            .where(Assignment.request_id == ServiceRequest.id, ServiceRequest.asset_id == asset.id)
            .where(Assignment.technician_id == TechnicianProfile.id, TechnicianProfile.user_id == ctx.user.id)
            .where(Assignment.status.not_in([AssignmentStatus.DECLINED, AssignmentStatus.UNASSIGNED]))
        )
    ):
        raise AppError(404, "not_found", "Asset not found")

    reqs = list(
        db.scalars(
            visible(select(ServiceRequest), ctx)
            .where(ServiceRequest.asset_id == asset.id)
            .order_by(ServiceRequest.created_at.desc(), ServiceRequest.id)
            .limit(50)
        )
    )
    items = build_items(db, load_calendar(db, ctx.organization_id), reqs) if reqs else []
    seen = {r.id for r in reqs}

    rows = db.execute(
        select(AssetServiceHistory, ServiceRequest, User.full_name)
        .join(ServiceRequest, ServiceRequest.id == AssetServiceHistory.request_id)
        .outerjoin(TechnicianProfile, TechnicianProfile.id == AssetServiceHistory.technician_id)
        .outerjoin(User, User.id == TechnicianProfile.user_id)
        .where(
            AssetServiceHistory.asset_id == asset.id,
            AssetServiceHistory.organization_id == ctx.organization_id,
        )
        .order_by(AssetServiceHistory.serviced_at.desc())
        .limit(100)
    ).all()
    request_ids = [r.id for _, r, _ in rows]
    usage: dict[uuid.UUID, list[MaterialLine]] = {}
    for u, item in db.execute(
        select(MaterialUsage, InventoryItem)
        .join(InventoryItem, InventoryItem.id == MaterialUsage.item_id)
        .where(MaterialUsage.request_id.in_(request_ids))
        .order_by(MaterialUsage.created_at)
    ).all():
        usage.setdefault(u.request_id, []).append(
            MaterialLine(
                item_code=item.code, item_name=item.name, unit=item.unit, quantity=u.quantity, total=u.total
            )
        )
    files: dict[uuid.UUID, list[FileOut]] = {}
    for f in db.scalars(
        select(EvidenceFile).where(EvidenceFile.request_id.in_(request_ids)).order_by(EvidenceFile.created_at)
    ):
        # Only link files the caller can actually download (technicians: their own jobs).
        if (ctx.role in STAFF or f.request_id in seen) and not hidden_from(ctx, db, f):
            files.setdefault(f.request_id, []).append(file_out(f))
    history = [
        ServiceEntry(
            request_id=r.id,
            number=r.number,
            title=r.title,
            status=r.status,
            serviced_at=h.serviced_at,
            technician_name=name,
            outcome=h.outcome,
            materials=usage.get(r.id, []),
            materials_total=sum(m.total for m in usage.get(r.id, [])),
            attachments=files.get(r.id, []),
        )
        for h, r, name in rows
    ]

    upcoming: list[NextMaintenance] = []
    if asset.status != AssetStatus.RETIRED:
        for p in db.scalars(
            select(MaintenancePlan).where(MaintenancePlan.asset_id == asset.id, MaintenancePlan.is_enabled)
        ):
            done = set(
                db.scalars(
                    select(ServiceRequest.occurrence_date).where(ServiceRequest.maintenance_plan_id == p.id)
                )
            )
            if d := next_occurrence(p, {x for x in done if x is not None}):
                upcoming.append(NextMaintenance(plan_id=p.id, title=p.title, occurrence_date=d))

    prop = db.get_one(Property, asset.property_id)
    return AssetHistoryOut(
        asset=AssetOut.model_validate(asset),
        property=PropertyRef(id=prop.id, name=prop.name, address=prop.address),
        open_requests=[i for i in items if i.status not in CLOSED],
        requests=items,
        last_completed=history[0] if history else None,
        next_maintenance=min(upcoming, key=lambda x: x.occurrence_date) if upcoming else None,
        history=history,
    )
