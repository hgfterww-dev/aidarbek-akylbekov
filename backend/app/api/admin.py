import uuid
from datetime import date, time
from typing import Annotated
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.crud import get_or_404
from app.deps import DB, Admin, Ctx, Member, Staff
from app.errors import AppError
from app.models import (
    BusinessHours,
    Holiday,
    Organization,
    OrganizationMembership,
    Role,
    TechnicianAvailability,
    TechnicianProfile,
    TechnicianSkill,
    TechnicianTimeOff,
    User,
    UserSession,
)
from app.security import audit, hash_password, now

router = APIRouter(tags=["administration"])
Skill = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=64)]


# Organization settings


class OrgSettings(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    timezone: str
    currency: str


class OrgPatch(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)] | None = None
    timezone: Annotated[str, Field(max_length=64)] | None = None


@router.get("/organizations/current/settings")
def org_settings(ctx: Admin, db: DB) -> OrgSettings:
    o = db.get_one(Organization, ctx.organization_id)
    return OrgSettings(id=o.id, name=o.name, slug=o.slug, timezone=o.timezone, currency=o.currency)


@router.patch("/organizations/current/settings")
def update_org(body: OrgPatch, ctx: Admin, db: DB) -> OrgSettings:
    o = db.get_one(Organization, ctx.organization_id)
    data = body.model_dump(exclude_none=True)
    if "timezone" in data:
        try:
            ZoneInfo(data["timezone"])
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise AppError(422, "invalid_timezone", "Unknown IANA timezone", {"field": "timezone"}) from exc
    before = {k: getattr(o, k) for k in data}
    for k, v in data.items():
        setattr(o, k, v)
    audit(
        db,
        "organization.updated",
        "organization",
        o.id,
        organization_id=o.id,
        actor_id=ctx.user.id,
        before=before,
        after=data,
    )
    db.commit()
    return org_settings(ctx, db)


# Business hours and holidays


class Interval(BaseModel):
    weekday: Annotated[int, Field(ge=0, le=6, description="0 = Monday")]
    opens_at: time
    closes_at: time


class HoursIn(BaseModel):
    intervals: Annotated[list[Interval], Field(max_length=50)]

    @model_validator(mode="after")
    def _check(self) -> "HoursIn":
        by_day: dict[int, list[Interval]] = {}
        for i in self.intervals:
            if i.closes_at <= i.opens_at:
                raise ValueError("closes_at must be after opens_at")
            by_day.setdefault(i.weekday, []).append(i)
        for items in by_day.values():
            items.sort(key=lambda x: x.opens_at)
            if any(a.closes_at > b.opens_at for a, b in zip(items, items[1:], strict=False)):
                raise ValueError("intervals on the same day must not overlap")
        return self


@router.get("/business-hours")
def get_hours(ctx: Staff, db: DB) -> list[Interval]:
    rows = db.scalars(
        select(BusinessHours)
        .where(BusinessHours.organization_id == ctx.organization_id)
        .order_by(BusinessHours.weekday, BusinessHours.opens_at)
    )
    return [Interval(weekday=r.weekday, opens_at=r.opens_at, closes_at=r.closes_at) for r in rows]


@router.put("/business-hours")
def put_hours(body: HoursIn, ctx: Admin, db: DB) -> list[Interval]:
    before = [i.model_dump(mode="json") for i in get_hours(ctx, db)]
    db.execute(delete(BusinessHours).where(BusinessHours.organization_id == ctx.organization_id))
    for i in body.intervals:
        db.add(BusinessHours(organization_id=ctx.organization_id, **i.model_dump()))
    audit(
        db,
        "business_hours.updated",
        "organization",
        ctx.organization_id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        before={"intervals": before},
        after={"intervals": [i.model_dump(mode="json") for i in body.intervals]},
    )
    db.commit()
    return get_hours(ctx, db)


class HolidayIn(BaseModel):
    day: date
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class HolidayOut(HolidayIn):
    id: uuid.UUID


@router.get("/holidays")
def list_holidays(ctx: Staff, db: DB) -> list[HolidayOut]:
    rows = db.scalars(
        select(Holiday).where(Holiday.organization_id == ctx.organization_id).order_by(Holiday.day)
    )
    return [HolidayOut(id=h.id, day=h.day, name=h.name) for h in rows]


@router.post("/holidays", status_code=201)
def add_holiday(body: HolidayIn, ctx: Admin, db: DB) -> HolidayOut:
    h = Holiday(organization_id=ctx.organization_id, **body.model_dump())
    db.add(h)
    db.flush()
    audit(
        db,
        "holiday.created",
        "holiday",
        h.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after=body.model_dump(mode="json"),
    )
    db.commit()
    return HolidayOut(id=h.id, day=h.day, name=h.name)


@router.delete("/holidays/{holiday_id}", status_code=204)
def delete_holiday(holiday_id: uuid.UUID, ctx: Admin, db: DB) -> None:
    h = get_or_404(db, Holiday, holiday_id, ctx.organization_id, "Holiday")
    audit(
        db,
        "holiday.deleted",
        "holiday",
        h.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        before={"day": h.day.isoformat(), "name": h.name},
    )
    db.delete(h)
    db.commit()


# Staff


class StaffIn(BaseModel):
    email: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    ]
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    role: Role
    password: Annotated[str, Field(min_length=10, max_length=256)] | None = None


class StaffPatch(BaseModel):
    role: Role | None = None
    is_active: bool | None = None


class StaffOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    role: Role
    is_active: bool


def ensure_tech_profile(db: Session, org: uuid.UUID, user_id: uuid.UUID) -> None:
    exists = db.scalar(
        select(TechnicianProfile).where(
            TechnicianProfile.organization_id == org, TechnicianProfile.user_id == user_id
        )
    )
    if exists is None:
        db.add(TechnicianProfile(organization_id=org, user_id=user_id))


def staff_out(db: Session, m: OrganizationMembership) -> StaffOut:
    u = db.get_one(User, m.user_id)
    return StaffOut(user_id=u.id, email=u.email, full_name=u.full_name, role=m.role, is_active=m.is_active)


@router.post("/staff", status_code=201)
def add_staff(body: StaffIn, ctx: Admin, db: DB) -> StaffOut:
    email = body.email.lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user is None:
        if not body.password:
            raise AppError(
                422, "password_required", "A new account needs an initial password", {"field": "password"}
            )
        user = User(email=email, full_name=body.full_name, password_hash=hash_password(body.password))
        db.add(user)
        db.flush()
    m = OrganizationMembership(organization_id=ctx.organization_id, user_id=user.id, role=body.role)
    db.add(m)
    db.flush()
    if body.role == Role.TECHNICIAN:
        ensure_tech_profile(db, ctx.organization_id, user.id)
    audit(
        db,
        "membership.created",
        "membership",
        m.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after={"user_id": str(user.id), "email": email, "role": body.role.value},
    )
    db.commit()
    return staff_out(db, m)


@router.patch("/staff/{user_id}")
def update_staff(user_id: uuid.UUID, body: StaffPatch, ctx: Admin, db: DB) -> StaffOut:
    m = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.organization_id == ctx.organization_id,
            OrganizationMembership.user_id == user_id,
        )
    )
    if m is None:
        raise AppError(404, "not_found", "Staff member not found")
    if user_id == ctx.user.id:
        raise AppError(
            403, "self_change_forbidden", "Admins cannot change their own role or deactivate themselves"
        )
    before = {"role": m.role.value, "is_active": m.is_active}
    if body.role is not None and body.role != m.role:
        m.role = body.role
        if body.role == Role.TECHNICIAN:
            ensure_tech_profile(db, ctx.organization_id, user_id)
        audit(
            db,
            "membership.role_changed",
            "membership",
            m.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            before={"role": before["role"]},
            after={"role": body.role.value},
        )
    if body.is_active is not None and body.is_active != m.is_active:
        m.is_active = body.is_active
        db.execute(
            update(TechnicianProfile)
            .where(
                TechnicianProfile.organization_id == ctx.organization_id, TechnicianProfile.user_id == user_id
            )
            .values(is_active=body.is_active)
        )
        revoked = 0
        if not body.is_active:
            revoked = len(
                db.scalars(
                    update(UserSession)
                    .where(
                        UserSession.user_id == user_id,
                        UserSession.organization_id == ctx.organization_id,
                        UserSession.revoked_at.is_(None),
                    )
                    .values(revoked_at=now())
                    .returning(UserSession.id)
                ).all()
            )
        audit(
            db,
            "membership.activated" if body.is_active else "membership.deactivated",
            "membership",
            m.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            before={"is_active": before["is_active"]},
            after={"is_active": body.is_active, "sessions_revoked": revoked},
        )
    db.commit()
    return staff_out(db, m)


# Technicians


class AvailabilityIn(BaseModel):
    weekday: Annotated[int, Field(ge=0, le=6)]
    start_time: time
    end_time: time


class TechOut(BaseModel):
    technician_id: uuid.UUID
    user_id: uuid.UUID
    name: str
    is_active: bool
    skills: list[str]
    availability: list[AvailabilityIn]


class TechPatch(BaseModel):
    skills: Annotated[list[Skill], Field(max_length=30)] | None = None
    availability: Annotated[list[AvailabilityIn], Field(max_length=50)] | None = None


class TimeOffIn(BaseModel):
    start_at: AwareDatetime
    end_at: AwareDatetime
    reason: Annotated[str, Field(max_length=500)] = ""


class TimeOffOut(TimeOffIn):
    id: uuid.UUID


def tech_out(db: Session, t: TechnicianProfile) -> TechOut:
    skills = sorted(db.scalars(select(TechnicianSkill.skill).where(TechnicianSkill.technician_id == t.id)))
    avail = db.scalars(
        select(TechnicianAvailability)
        .where(TechnicianAvailability.technician_id == t.id)
        .order_by(TechnicianAvailability.weekday, TechnicianAvailability.start_time)
    )
    return TechOut(
        technician_id=t.id,
        user_id=t.user_id,
        name=db.get_one(User, t.user_id).full_name,
        is_active=t.is_active,
        skills=skills,
        availability=[
            AvailabilityIn(weekday=a.weekday, start_time=a.start_time, end_time=a.end_time) for a in avail
        ],
    )


def require_viewer(ctx: Ctx) -> None:
    if ctx.role not in (Role.ADMIN, Role.DISPATCHER, Role.TECHNICIAN):
        raise AppError(403, "forbidden", "Not allowed")


@router.get("/technicians")
def list_technicians(ctx: Member, db: DB) -> list[TechOut]:
    require_viewer(ctx)
    techs = db.scalars(
        select(TechnicianProfile)
        .join(User, User.id == TechnicianProfile.user_id)
        .where(TechnicianProfile.organization_id == ctx.organization_id)
        .order_by(User.full_name)
    )
    return [tech_out(db, t) for t in techs]


@router.patch("/technicians/{technician_id}")
def update_technician(technician_id: uuid.UUID, body: TechPatch, ctx: Admin, db: DB) -> TechOut:
    t = get_or_404(db, TechnicianProfile, technician_id, ctx.organization_id, "Technician")
    before = tech_out(db, t).model_dump(mode="json", include={"skills", "availability"})
    if body.skills is not None:
        db.execute(delete(TechnicianSkill).where(TechnicianSkill.technician_id == t.id))
        for s in sorted(set(body.skills)):
            db.add(TechnicianSkill(organization_id=ctx.organization_id, technician_id=t.id, skill=s))
    if body.availability is not None:
        if any(a.end_time <= a.start_time for a in body.availability):
            raise AppError(422, "invalid_interval", "end_time must be after start_time")
        db.execute(delete(TechnicianAvailability).where(TechnicianAvailability.technician_id == t.id))
        for a in body.availability:
            db.add(
                TechnicianAvailability(
                    organization_id=ctx.organization_id, technician_id=t.id, **a.model_dump()
                )
            )
    db.flush()
    after = tech_out(db, t)
    audit(
        db,
        "technician.updated",
        "technician",
        t.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        before=before,
        after=after.model_dump(mode="json", include={"skills", "availability"}),
    )
    db.commit()
    return after


@router.get("/technicians/{technician_id}/time-off")
def list_time_off(technician_id: uuid.UUID, ctx: Staff, db: DB) -> list[TimeOffOut]:
    t = get_or_404(db, TechnicianProfile, technician_id, ctx.organization_id, "Technician")
    rows = db.scalars(
        select(TechnicianTimeOff)
        .where(TechnicianTimeOff.technician_id == t.id, TechnicianTimeOff.end_at > func.now())
        .order_by(TechnicianTimeOff.start_at)
        .limit(100)
    )
    return [TimeOffOut(id=o.id, start_at=o.start_at, end_at=o.end_at, reason=o.reason) for o in rows]


@router.post("/technicians/{technician_id}/time-off", status_code=201)
def add_time_off(technician_id: uuid.UUID, body: TimeOffIn, ctx: Staff, db: DB) -> TimeOffOut:
    t = get_or_404(db, TechnicianProfile, technician_id, ctx.organization_id, "Technician")
    if body.end_at <= body.start_at:
        raise AppError(422, "invalid_interval", "end_at must be after start_at")
    o = TechnicianTimeOff(organization_id=ctx.organization_id, technician_id=t.id, **body.model_dump())
    db.add(o)
    db.flush()
    audit(
        db,
        "technician.time_off_added",
        "technician",
        t.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after=body.model_dump(mode="json"),
    )
    db.commit()
    return TimeOffOut(id=o.id, start_at=o.start_at, end_at=o.end_at, reason=o.reason)
