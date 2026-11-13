import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from enum import StrEnum
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import Select, cast, exists, func, select
from sqlalchemy.orm import Session
from sqlalchemy.types import Date

from app.deps import DB, Ctx, Staff
from app.errors import AppError
from app.models import (
    Assignment,
    AssignmentStatus,
    Estimate,
    EstimateStatus,
    MaterialUsage,
    Organization,
    OrganizationMembership,
    Priority,
    RequestStatus,
    Role,
    ServiceCategory,
    ServiceRequest,
    TechnicianAvailability,
    TechnicianProfile,
    TechnicianTimeOff,
    User,
)

router = APIRouter(prefix="/reports", tags=["reports"])
R = ServiceRequest
S = RequestStatus
OPEN = [S.SUBMITTED, S.TRIAGED, S.SCHEDULED, S.ACCEPTED, S.IN_PROGRESS, S.BLOCKED, S.REOPENED]
PLANNED = [
    AssignmentStatus.SCHEDULED,
    AssignmentStatus.ACCEPTED,
    AssignmentStatus.IN_PROGRESS,
    AssignmentStatus.COMPLETED,
]
MAX_RANGE_DAYS = 366
ESTIMATE_NOTE = "Sum of currently approved estimates decided in the range. Estimates, not collected revenue."


@dataclass(frozen=True)
class Range:
    start_date: date
    end_date: date
    tz: ZoneInfo

    @property
    def start(self) -> datetime:
        return datetime.combine(self.start_date, time(), self.tz)

    @property
    def end(self) -> datetime:
        return datetime.combine(self.end_date + timedelta(days=1), time(), self.tz)

    def days(self) -> list[date]:
        return [
            self.start_date + timedelta(days=i) for i in range((self.end_date - self.start_date).days + 1)
        ]


def org_range(db: Session, ctx: Ctx, start: date | None, end: date | None, default_days: int = 30) -> Range:
    tz = ZoneInfo(db.get_one(Organization, ctx.organization_id).timezone)
    end = end or datetime.now(tz).date()
    start = start or end - timedelta(days=default_days - 1)
    if start > end or (end - start).days >= MAX_RANGE_DAYS:
        raise AppError(
            422, "invalid_range", f"from must be <= to and the range at most {MAX_RANGE_DAYS} days"
        )
    return Range(start, end, tz)


def filtered[St: Select[*tuple[Any, ...]]](
    stmt: St, ctx: Ctx, category_id: uuid.UUID | None, technician_id: uuid.UUID | None
) -> St:
    stmt = stmt.where(R.organization_id == ctx.organization_id)
    if category_id:
        stmt = stmt.where(R.category_id == category_id)
    if technician_id:
        stmt = stmt.where(
            exists(
                select(Assignment.id).where(
                    Assignment.request_id == R.id,
                    Assignment.technician_id == technician_id,
                    Assignment.status.in_(PLANNED),
                )
            )
        )
    return stmt


class RangeOut(BaseModel):
    start: date
    end: date
    timezone: str


class TechUtilization(BaseModel):
    technician_id: uuid.UUID
    name: str
    planned_minutes: int
    available_minutes: int
    utilization_percent: float


class Utilization(BaseModel):
    definition: str
    planned_minutes: int
    available_minutes: int
    raw_ratio: float | None
    utilization_percent: float | None
    technicians: list[TechUtilization]


class Dashboard(BaseModel):
    range: RangeOut
    by_status: dict[str, int]
    open_requests: int
    overdue_requests: int
    upcoming_appointments_7d: int
    created_in_range: int
    completed_in_range: int
    utilization: Utilization
    approved_estimates_total: int
    approved_estimates_note: str
    material_cost_total: int
    currency: str


def utilization(db: Session, ctx: Ctx, rng: Range, technician_id: uuid.UUID | None) -> Utilization:
    stmt = (
        select(TechnicianProfile.id, User.full_name)
        .join(User, User.id == TechnicianProfile.user_id)
        .join(
            OrganizationMembership,
            (OrganizationMembership.user_id == User.id)
            & (OrganizationMembership.organization_id == TechnicianProfile.organization_id),
        )
        .where(
            TechnicianProfile.organization_id == ctx.organization_id,
            TechnicianProfile.is_active,
            User.is_active,
            OrganizationMembership.is_active,
            OrganizationMembership.role == Role.TECHNICIAN,
        )
    )
    if technician_id:
        stmt = stmt.where(TechnicianProfile.id == technician_id)
    techs = db.execute(stmt.order_by(User.full_name)).all()
    ids = [t for t, _ in techs]
    windows: dict[uuid.UUID, dict[int, list[tuple[time, time]]]] = {t: {} for t in ids}
    for w in db.scalars(select(TechnicianAvailability).where(TechnicianAvailability.technician_id.in_(ids))):
        windows[w.technician_id].setdefault(w.weekday, []).append((w.start_time, w.end_time))
    offs: dict[uuid.UUID, list[tuple[datetime, datetime]]] = {t: [] for t in ids}
    for o in db.scalars(
        select(TechnicianTimeOff).where(
            TechnicianTimeOff.technician_id.in_(ids),
            TechnicianTimeOff.start_at < rng.end,
            TechnicianTimeOff.end_at > rng.start,
        )
    ):
        offs[o.technician_id].append((o.start_at, o.end_at))
    planned_rows = db.execute(
        select(
            Assignment.technician_id,
            func.sum(
                func.extract(
                    "epoch",
                    func.least(Assignment.end_at, rng.end) - func.greatest(Assignment.start_at, rng.start),
                )
                / 60
            ),
        )
        .where(
            Assignment.technician_id.in_(ids),
            Assignment.status.in_(PLANNED),
            Assignment.start_at < rng.end,
            Assignment.end_at > rng.start,
        )
        .group_by(Assignment.technician_id)
    ).all()
    planned = {t: int(m or 0) for t, m in planned_rows}
    out = []
    for tid, name in techs:
        avail = timedelta()
        for day in rng.days():
            for a, b in windows[tid].get(day.weekday(), []):
                s, e = datetime.combine(day, a, rng.tz), datetime.combine(day, b, rng.tz)
                avail += e - s
                for os, oe in offs[tid]:
                    lo, hi = max(s, os), min(e, oe)
                    if hi > lo:
                        avail -= hi - lo
        av = int(avail.total_seconds() // 60)
        pl = planned.get(tid, 0)
        out.append(
            TechUtilization(
                technician_id=tid,
                name=name,
                planned_minutes=pl,
                available_minutes=av,
                utilization_percent=round(min(pl / av, 1) * 100, 1) if av else 0.0,
            )
        )
    total_pl = sum(t.planned_minutes for t in out)
    total_av = sum(t.available_minutes for t in out)
    ratio = total_pl / total_av if total_av else None
    return Utilization(
        definition=(
            "sum of planned assignment minutes (scheduled, accepted, in progress, completed; clipped to the "
            "range) / sum of weekly availability minutes minus time off, for active technicians, in the "
            "organization timezone. Active assignments cannot overlap (DB constraint); work booked outside "
            "availability can push the raw ratio above 1, so the displayed percentage is capped at 100."
        ),
        planned_minutes=total_pl,
        available_minutes=total_av,
        raw_ratio=round(ratio, 4) if ratio is not None else None,
        utilization_percent=round(min(ratio, 1) * 100, 1) if ratio is not None else None,
        technicians=out,
    )


@router.get("/dashboard")
def dashboard(
    ctx: Staff,
    db: DB,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
    category_id: uuid.UUID | None = None,
    technician_id: uuid.UUID | None = None,
) -> Dashboard:
    rng = org_range(db, ctx, start, end)

    def count(*conds: Any) -> int:
        return (
            db.scalar(
                filtered(select(func.count()).select_from(R), ctx, category_id, technician_id).where(*conds)
            )
            or 0
        )

    by_status = dict(
        db.execute(
            filtered(select(R.status, func.count()), ctx, category_id, technician_id).group_by(R.status)
        ).all()
    )
    upcoming = (
        select(func.count())
        .select_from(Assignment)
        .join(R, R.id == Assignment.request_id)
        .where(
            Assignment.active,
            Assignment.start_at >= func.now(),
            Assignment.start_at < func.now() + timedelta(days=7),
        )
    )
    if technician_id:
        upcoming = upcoming.where(Assignment.technician_id == technician_id)
    upcoming = filtered(upcoming, ctx, category_id, None)
    est = filtered(
        select(func.coalesce(func.sum(Estimate.total), 0))
        .select_from(Estimate)
        .join(R, R.id == Estimate.request_id),
        ctx,
        category_id,
        technician_id,
    ).where(
        Estimate.status == EstimateStatus.APPROVED,
        Estimate.decided_at >= rng.start,
        Estimate.decided_at < rng.end,
    )
    usage = filtered(
        select(func.coalesce(func.sum(MaterialUsage.total), 0))
        .select_from(MaterialUsage)
        .join(R, R.id == MaterialUsage.request_id),
        ctx,
        category_id,
        technician_id,
    ).where(MaterialUsage.created_at >= rng.start, MaterialUsage.created_at < rng.end)
    return Dashboard(
        range=RangeOut(start=rng.start_date, end=rng.end_date, timezone=str(rng.tz)),
        by_status={s.value: by_status.get(s, 0) for s in S},
        open_requests=count(R.status.in_(OPEN)),
        overdue_requests=count(
            R.status.in_(OPEN), R.completed_at.is_(None), R.sla_paused_at.is_(None), R.sla_due_at < func.now()
        ),
        upcoming_appointments_7d=db.scalar(upcoming) or 0,
        created_in_range=count(R.created_at >= rng.start, R.created_at < rng.end),
        completed_in_range=count(R.completed_at >= rng.start, R.completed_at < rng.end),
        utilization=utilization(db, ctx, rng, technician_id),
        approved_estimates_total=int(db.scalar(est) or 0),
        approved_estimates_note=ESTIMATE_NOTE,
        material_cost_total=int(db.scalar(usage) or 0),
        currency="KGS",
    )


class DailyPoint(BaseModel):
    date: date
    created: int
    completed: int


class DailySeries(BaseModel):
    range: RangeOut
    unit: str
    points: list[DailyPoint]


@router.get("/daily")
def daily(
    ctx: Staff,
    db: DB,
    days: Annotated[int, Query(ge=1, le=90)] = 14,
    category_id: uuid.UUID | None = None,
    technician_id: uuid.UUID | None = None,
) -> DailySeries:
    rng = org_range(db, ctx, None, None, default_days=days)
    tzname = str(rng.tz)

    def per_day(col: Any) -> dict[date, int]:
        d = cast(func.timezone(tzname, col), Date)
        rows = db.execute(
            filtered(select(d, func.count()), ctx, category_id, technician_id)
            .where(col >= rng.start, col < rng.end)
            .group_by(d)
        ).all()
        return {day: n for day, n in rows if isinstance(day, date)}

    created, completed = per_day(R.created_at), per_day(R.completed_at)
    return DailySeries(
        range=RangeOut(start=rng.start_date, end=rng.end_date, timezone=tzname),
        unit="requests per day",
        points=[
            DailyPoint(date=d, created=created.get(d, 0), completed=completed.get(d, 0)) for d in rng.days()
        ],
    )


class By(StrEnum):
    PRIORITY = "priority"
    CATEGORY = "category"


class Slice(BaseModel):
    key: str
    label: str
    count: int


class Distribution(BaseModel):
    range: RangeOut
    by: By
    unit: str
    slices: list[Slice]


@router.get("/distribution")
def distribution(
    ctx: Staff,
    db: DB,
    by: By = By.PRIORITY,
    start: Annotated[date | None, Query(alias="from")] = None,
    end: Annotated[date | None, Query(alias="to")] = None,
    category_id: uuid.UUID | None = None,
    technician_id: uuid.UUID | None = None,
) -> Distribution:
    rng = org_range(db, ctx, start, end)
    col = R.priority if by == By.PRIORITY else R.category_id
    rows = dict(
        db.execute(
            filtered(select(col, func.count()), ctx, category_id, technician_id)
            .where(R.created_at >= rng.start, R.created_at < rng.end)
            .group_by(col)
        ).all()
    )
    if by == By.PRIORITY:
        slices = [Slice(key=p.value, label=p.value.title(), count=rows.get(p, 0)) for p in Priority]
    else:
        cats = db.scalars(
            select(ServiceCategory)
            .where(ServiceCategory.organization_id == ctx.organization_id)
            .order_by(ServiceCategory.name)
        )
        slices = [Slice(key=str(c.id), label=c.name, count=rows.get(c.id, 0)) for c in cats]
    return Distribution(
        range=RangeOut(start=rng.start_date, end=rng.end_date, timezone=str(rng.tz)),
        by=by,
        unit="requests created in range",
        slices=slices,
    )
