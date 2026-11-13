import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Body, Query
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, StringConstraints, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.requests import RequestDetail, detail
from app.crud import ref_or_422
from app.deps import DB, Ctx, Member, Staff
from app.errors import AppError
from app.idempotency import IdemKey, idempotent
from app.lifecycle import (
    STAFF,
    S,
    active_assignment,
    check_slot,
    end_assignment,
    ensure_slot,
    estimate_blocks_start,
    get_tech,
    is_assigned_tech,
    notify,
    request_or_404,
    staff_ids,
    tech_user_id,
    transition,
    validate_window,
)
from app.models import (
    AssetServiceHistory,
    Assignment,
    AssignmentStatus,
    EvidenceFile,
    FileKind,
    NoteVisibility,
    Priority,
    Role,
    ServiceCategory,
    ServiceRequest,
    TechnicianAvailability,
    TechnicianProfile,
    TechnicianTimeOff,
    User,
    WorkNote,
)
from app.security import audit, now
from app.sla import BUDGET_MINUTES, business_time_between, load_calendar, schedule

router = APIRouter(prefix="/requests", tags=["lifecycle"])
schedule_router = APIRouter(tags=["scheduling"])

Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]


class ReasonIn(BaseModel):
    reason: Reason


class OptionalReasonIn(BaseModel):
    reason: Reason | None = None


OptionalBody = Annotated[OptionalReasonIn | None, Body()]


class AssignIn(BaseModel):
    technician_id: uuid.UUID
    start_at: AwareDatetime
    end_at: AwareDatetime
    reason: Reason | None = None

    @model_validator(mode="after")
    def _order(self) -> "AssignIn":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class CompleteIn(BaseModel):
    completion_note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=20, max_length=3000)]


class PriorityIn(BaseModel):
    priority: Priority
    reason: Reason


class CategoryIn(BaseModel):
    category_id: uuid.UUID
    reason: Reason


class DuplicateIn(BaseModel):
    duplicate_of_id: uuid.UUID
    reason: Reason | None = None


def run(
    db: Session,
    ctx: Ctx,
    command: str,
    key: str | None,
    request_id: uuid.UUID,
    body: BaseModel | None,
    fn: Callable[[ServiceRequest], None],
) -> JSONResponse:
    payload = {"request_id": str(request_id), "body": body.model_dump(mode="json") if body else None}

    def go() -> RequestDetail:
        req = request_or_404(db, ctx, request_id)
        fn(req)
        db.flush()
        db.refresh(req)
        return detail(db, ctx, req)

    return idempotent(db, ctx, command, key, payload, go)


def note(db: Session, ctx: Ctx, req: ServiceRequest, body: str, visibility: NoteVisibility) -> None:
    db.add(
        WorkNote(
            organization_id=ctx.organization_id,
            request_id=req.id,
            author_id=ctx.user.id,
            visibility=visibility,
            body=body,
        )
    )


def require_assigned(db: Session, ctx: Ctx, req: ServiceRequest) -> Assignment:
    a = active_assignment(db, req.id)
    if a is None or not is_assigned_tech(db, ctx, req.id):
        raise AppError(403, "forbidden", "Only the assigned technician can perform this action")
    return a


def set_assignment_status(db: Session, a: Assignment, status: AssignmentStatus) -> None:
    a.status = status
    db.add(a)


def place(db: Session, ctx: Ctx, req: ServiceRequest, body: AssignIn, reschedule: bool) -> None:
    cal = load_calendar(db, ctx.organization_id)
    tech = get_tech(db, ctx.organization_id, body.technician_id)
    validate_window(body.start_at, body.end_at, now())
    ensure_slot(
        check_slot(
            db,
            cal,
            tech,
            db.get_one(ServiceCategory, req.category_id),
            body.start_at,
            body.end_at,
            ignore_request=req.id,
        )
    )
    old = None
    if reschedule:
        transition(db, ctx, req, {S.SCHEDULED, S.ACCEPTED}, S.SCHEDULED, reason=body.reason)
        old = active_assignment(db, req.id)
        if old:
            end_assignment(db, old, AssignmentStatus.UNASSIGNED, body.reason or "Rescheduled")
    else:
        transition(db, ctx, req, {S.TRIAGED}, S.SCHEDULED)
    a = Assignment(
        organization_id=ctx.organization_id,
        request_id=req.id,
        technician_id=tech.id,
        start_at=body.start_at,
        end_at=body.end_at,
        assigned_by=ctx.user.id,
    )
    db.add(a)
    db.flush()
    audit(
        db,
        "assignment.created",
        "assignment",
        a.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after={
            "request_id": str(req.id),
            "technician_id": str(tech.id),
            "start_at": body.start_at.isoformat(),
            "end_at": body.end_at.isoformat(),
            "replaces": str(old.id) if old else None,
        },
    )
    notify(
        db, ctx.organization_id, [tech.user_id], "assignment.created", f"New assignment: {req.title}", req.id
    )
    if old and old.technician_id != tech.id:
        notify(
            db,
            ctx.organization_id,
            [tech_user_id(db, old.technician_id)],
            "assignment.removed",
            f"Assignment removed: {req.title}",
            req.id,
        )


@router.post("/{request_id}/triage", response_model=RequestDetail)
def triage(
    request_id: uuid.UUID, ctx: Staff, db: DB, key: IdemKey = None, body: OptionalBody = None
) -> JSONResponse:
    b = body or OptionalReasonIn()

    def fn(req: ServiceRequest) -> None:
        transition(db, ctx, req, {S.SUBMITTED, S.REOPENED}, S.TRIAGED, reason=b.reason)
        if b.reason:
            note(db, ctx, req, f"Triage: {b.reason}", NoteVisibility.INTERNAL)

    return run(db, ctx, "request.triage", key, request_id, b, fn)


@router.post("/{request_id}/assign", response_model=RequestDetail)
def assign(request_id: uuid.UUID, body: AssignIn, ctx: Staff, db: DB, key: IdemKey = None) -> JSONResponse:
    return run(db, ctx, "request.assign", key, request_id, body, lambda req: place(db, ctx, req, body, False))


@router.post("/{request_id}/reschedule", response_model=RequestDetail)
def reschedule(
    request_id: uuid.UUID, body: AssignIn, ctx: Staff, db: DB, key: IdemKey = None
) -> JSONResponse:
    return run(
        db, ctx, "request.reschedule", key, request_id, body, lambda req: place(db, ctx, req, body, True)
    )


@router.post("/{request_id}/unassign", response_model=RequestDetail)
def unassign(request_id: uuid.UUID, body: ReasonIn, ctx: Staff, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        transition(db, ctx, req, {S.SCHEDULED, S.ACCEPTED}, S.TRIAGED, reason=body.reason)
        if a := active_assignment(db, req.id):
            end_assignment(db, a, AssignmentStatus.UNASSIGNED, body.reason)
            notify(
                db,
                ctx.organization_id,
                [tech_user_id(db, a.technician_id)],
                "assignment.removed",
                f"Assignment removed: {req.title}",
                req.id,
            )

    return run(db, ctx, "request.unassign", key, request_id, body, fn)


@router.post("/{request_id}/accept", response_model=RequestDetail)
def accept(request_id: uuid.UUID, ctx: Member, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        a = require_assigned(db, ctx, req)
        transition(db, ctx, req, {S.SCHEDULED}, S.ACCEPTED)
        set_assignment_status(db, a, AssignmentStatus.ACCEPTED)

    return run(db, ctx, "request.accept", key, request_id, None, fn)


@router.post("/{request_id}/decline", response_model=RequestDetail)
def decline(request_id: uuid.UUID, body: ReasonIn, ctx: Member, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        a = require_assigned(db, ctx, req)
        transition(db, ctx, req, {S.SCHEDULED, S.ACCEPTED}, S.TRIAGED, reason=body.reason)
        end_assignment(db, a, AssignmentStatus.DECLINED, body.reason)
        notify(
            db,
            ctx.organization_id,
            staff_ids(db, ctx.organization_id),
            "assignment.declined",
            f"Technician declined: {req.title}",
            req.id,
            body.reason,
        )

    return run(db, ctx, "request.decline", key, request_id, body, fn)


@router.post("/{request_id}/start", response_model=RequestDetail)
def start(request_id: uuid.UUID, ctx: Member, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        a = require_assigned(db, ctx, req)
        if req.status == S.ACCEPTED and estimate_blocks_start(db, req.id):
            raise AppError(
                409, "estimate_not_approved", "The current estimate must be approved before work starts"
            )
        transition(db, ctx, req, {S.ACCEPTED}, S.IN_PROGRESS)
        set_assignment_status(db, a, AssignmentStatus.IN_PROGRESS)

    return run(db, ctx, "request.start", key, request_id, None, fn)


@router.post("/{request_id}/block", response_model=RequestDetail)
def block(request_id: uuid.UUID, body: ReasonIn, ctx: Member, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        require_assigned(db, ctx, req)
        transition(db, ctx, req, {S.IN_PROGRESS}, S.BLOCKED, reason=body.reason)
        note(db, ctx, req, f"Blocked: {body.reason}", NoteVisibility.INTERNAL)

    return run(db, ctx, "request.block", key, request_id, body, fn)


@router.post("/{request_id}/unblock", response_model=RequestDetail)
def unblock(request_id: uuid.UUID, body: ReasonIn, ctx: Member, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        require_assigned(db, ctx, req)
        transition(db, ctx, req, {S.BLOCKED}, S.IN_PROGRESS, reason=body.reason)
        note(db, ctx, req, f"Resolved: {body.reason}", NoteVisibility.INTERNAL)

    return run(db, ctx, "request.unblock", key, request_id, body, fn)


@router.post("/{request_id}/complete", response_model=RequestDetail)
def complete(
    request_id: uuid.UUID, body: CompleteIn, ctx: Member, db: DB, key: IdemKey = None
) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        a = require_assigned(db, ctx, req)
        if req.status == S.IN_PROGRESS and not db.scalar(
            select(EvidenceFile.id)
            .where(EvidenceFile.request_id == req.id, EvidenceFile.kind == FileKind.COMPLETION)
            .limit(1)
        ):
            raise AppError(422, "completion_image_required", "Upload at least one completion image first")
        t = now()
        transition(db, ctx, req, {S.IN_PROGRESS}, S.COMPLETED, values={"completed_at": t})
        end_assignment(db, a, AssignmentStatus.COMPLETED)
        note(db, ctx, req, body.completion_note, NoteVisibility.PUBLIC)
        if req.asset_id:
            db.add(
                AssetServiceHistory(
                    organization_id=ctx.organization_id,
                    asset_id=req.asset_id,
                    request_id=req.id,
                    technician_id=a.technician_id,
                    serviced_at=t,
                    outcome=body.completion_note,
                )
            )
        notify(
            db,
            ctx.organization_id,
            [req.requester_id],
            "request.completed",
            f"Work completed: {req.title}",
            req.id,
        )

    return run(db, ctx, "request.complete", key, request_id, body, fn)


@router.post("/{request_id}/close", response_model=RequestDetail)
def close(
    request_id: uuid.UUID, ctx: Member, db: DB, key: IdemKey = None, body: OptionalBody = None
) -> JSONResponse:
    b = body or OptionalReasonIn()

    def fn(req: ServiceRequest) -> None:
        if ctx.role in STAFF:
            if not b.reason:
                raise AppError(422, "reason_required", "Staff must document a reason to close a request")
        elif ctx.role != Role.REQUESTER:
            raise AppError(403, "forbidden", "Only the requester or staff can close a request")
        transition(db, ctx, req, {S.COMPLETED}, S.CLOSED, reason=b.reason, values={"closed_at": now()})

    return run(db, ctx, "request.close", key, request_id, b, fn)


@router.post("/{request_id}/reopen", response_model=RequestDetail)
def reopen(request_id: uuid.UUID, body: ReasonIn, ctx: Member, db: DB, key: IdemKey = None) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        if ctx.role != Role.REQUESTER:
            raise AppError(403, "forbidden", "Only the requester can request rework")
        transition(db, ctx, req, {S.COMPLETED}, S.REOPENED, reason=body.reason)
        note(db, ctx, req, f"Rework requested: {body.reason}", NoteVisibility.PUBLIC)
        notify(
            db,
            ctx.organization_id,
            staff_ids(db, ctx.organization_id),
            "request.reopened",
            f"Rework requested: {req.title}",
            req.id,
            body.reason,
        )

    return run(db, ctx, "request.reopen", key, request_id, body, fn)


@router.post("/{request_id}/cancel", response_model=RequestDetail)
def cancel(
    request_id: uuid.UUID, ctx: Member, db: DB, key: IdemKey = None, body: OptionalBody = None
) -> JSONResponse:
    b = body or OptionalReasonIn()

    def fn(req: ServiceRequest) -> None:
        if ctx.role in STAFF:
            if not b.reason:
                raise AppError(422, "reason_required", "Staff must give a reason to cancel a request")
            expected = {S.SUBMITTED, S.TRIAGED, S.SCHEDULED}
        elif ctx.role == Role.REQUESTER:
            expected = {S.SUBMITTED}
        else:
            raise AppError(403, "forbidden", "Technicians cannot cancel requests")
        transition(db, ctx, req, expected, S.CANCELED, reason=b.reason, values={"closed_at": now()})
        if a := active_assignment(db, req.id):
            end_assignment(db, a, AssignmentStatus.CANCELED, b.reason)
            notify(
                db,
                ctx.organization_id,
                [tech_user_id(db, a.technician_id)],
                "assignment.removed",
                f"Request canceled: {req.title}",
                req.id,
            )

    return run(db, ctx, "request.cancel", key, request_id, b, fn)


EDITABLE = {S.SUBMITTED, S.TRIAGED, S.SCHEDULED, S.ACCEPTED, S.IN_PROGRESS, S.BLOCKED, S.REOPENED}


def locked_editable(db: Session, req: ServiceRequest) -> ServiceRequest:
    locked = db.scalar(select(ServiceRequest).where(ServiceRequest.id == req.id).with_for_update())
    assert locked is not None
    if locked.status not in EDITABLE:
        raise AppError(409, "invalid_transition", f"Request in status {locked.status} cannot be changed")
    return locked


@router.post("/{request_id}/priority", response_model=RequestDetail)
def change_priority(
    request_id: uuid.UUID, body: PriorityIn, ctx: Staff, db: DB, key: IdemKey = None
) -> JSONResponse:
    def fn(r: ServiceRequest) -> None:
        req = locked_editable(db, r)
        before = {
            "priority": req.priority.value,
            "sla_budget_minutes": req.sla_budget_minutes,
            "sla_due_at": req.sla_due_at.isoformat() if req.sla_due_at else None,
        }
        cal, t = load_calendar(db, ctx.organization_id), now()
        if req.sla_paused_at is None and req.sla_due_at is not None:
            left = business_time_between(cal, t, req.sla_due_at)
            req.sla_consumed_minutes = req.sla_budget_minutes - int(left.total_seconds() // 60)
        req.priority = body.priority
        req.sla_budget_minutes = BUDGET_MINUTES[body.priority]
        if req.sla_paused_at is None:
            schedule(cal, req, t)
        audit(
            db,
            "request.priority_changed",
            "service_request",
            req.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            before=before,
            after={
                "priority": body.priority.value,
                "sla_budget_minutes": req.sla_budget_minutes,
                "sla_consumed_minutes": req.sla_consumed_minutes,
                "sla_due_at": req.sla_due_at.isoformat() if req.sla_due_at else None,
                "reason": body.reason,
            },
        )

    return run(db, ctx, "request.priority", key, request_id, body, fn)


@router.post("/{request_id}/category", response_model=RequestDetail)
def change_category(
    request_id: uuid.UUID, body: CategoryIn, ctx: Staff, db: DB, key: IdemKey = None
) -> JSONResponse:
    def fn(r: ServiceRequest) -> None:
        req = locked_editable(db, r)
        cat = ref_or_422(db, ServiceCategory, body.category_id, ctx.organization_id, "category_id")
        if not cat.is_enabled:
            raise AppError(422, "category_disabled", "Category is disabled", {"field": "category_id"})
        before = str(req.category_id)
        req.category_id = cat.id
        audit(
            db,
            "request.category_changed",
            "service_request",
            req.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            before={"category_id": before},
            after={"category_id": str(cat.id), "reason": body.reason},
        )

    return run(db, ctx, "request.category", key, request_id, body, fn)


@router.post("/{request_id}/duplicate", response_model=RequestDetail)
def mark_duplicate(
    request_id: uuid.UUID, body: DuplicateIn, ctx: Staff, db: DB, key: IdemKey = None
) -> JSONResponse:
    def fn(req: ServiceRequest) -> None:
        if body.duplicate_of_id == req.id:
            raise AppError(
                422, "invalid_reference", "A request cannot duplicate itself", {"field": "duplicate_of_id"}
            )
        ref_or_422(db, ServiceRequest, body.duplicate_of_id, ctx.organization_id, "duplicate_of_id")
        req.duplicate_of_id = body.duplicate_of_id
        audit(
            db,
            "request.duplicate_linked",
            "service_request",
            req.id,
            organization_id=ctx.organization_id,
            actor_id=ctx.user.id,
            after={"duplicate_of_id": str(body.duplicate_of_id), "reason": body.reason},
        )

    return run(db, ctx, "request.duplicate", key, request_id, body, fn)


# Scheduling views


class CandidateOut(BaseModel):
    technician_id: uuid.UUID
    name: str
    skills: list[str]
    missing_skills: list[str]
    eligible: bool
    reasons: list[str]
    conflicting_request_ids: list[uuid.UUID]
    active_assignments: int
    booked_minutes_that_day: int


class ScheduleItem(BaseModel):
    assignment_id: uuid.UUID
    request_id: uuid.UUID
    request_number: int
    title: str
    request_status: S
    technician_id: uuid.UUID
    technician_name: str
    start_at: datetime
    end_at: datetime
    status: AssignmentStatus
    conflict: bool


@router.get("/{request_id}/candidates")
def candidates(
    request_id: uuid.UUID, start_at: AwareDatetime, end_at: AwareDatetime, ctx: Staff, db: DB
) -> list[CandidateOut]:
    if end_at <= start_at:
        raise AppError(422, "invalid_appointment", "end_at must be after start_at")
    req = request_or_404(db, ctx, request_id)
    cat = db.get_one(ServiceCategory, req.category_id)
    cal = load_calendar(db, ctx.organization_id)
    local_day = start_at.astimezone(cal.tz).replace(hour=0, minute=0, second=0, microsecond=0)
    out = []
    techs = db.scalars(
        select(TechnicianProfile).where(TechnicianProfile.organization_id == ctx.organization_id)
    )
    for tech in techs:
        c = check_slot(db, cal, tech, cat, start_at, end_at, ignore_request=req.id)
        load = (
            db.scalar(select(func.count()).where(Assignment.technician_id == tech.id, Assignment.active)) or 0
        )
        day = db.scalar(
            select(
                func.coalesce(
                    func.sum(func.extract("epoch", Assignment.end_at - Assignment.start_at) / 60), 0
                )
            ).where(
                Assignment.technician_id == tech.id,
                Assignment.active,
                Assignment.start_at < local_day + timedelta(days=1),
                Assignment.end_at > local_day,
            )
        )
        out.append(
            CandidateOut(
                technician_id=tech.id,
                name=c.name,
                skills=c.skills,
                missing_skills=c.missing_skills,
                eligible=not c.reasons,
                reasons=c.reasons,
                conflicting_request_ids=c.conflicts,
                active_assignments=load,
                booked_minutes_that_day=int(day or 0),
            )
        )
    out.sort(key=lambda x: (not x.eligible, x.booked_minutes_that_day, x.name))
    return out


@schedule_router.get("/schedule")
def schedule_view(
    ctx: Member,
    db: DB,
    start: Annotated[AwareDatetime, Query(alias="from")],
    end: Annotated[AwareDatetime, Query(alias="to")],
    technician_id: uuid.UUID | None = None,
) -> list[ScheduleItem]:
    if end <= start or end - start > timedelta(days=31):
        raise AppError(422, "invalid_range", "Range must be positive and at most 31 days")
    if ctx.role not in (*STAFF, Role.TECHNICIAN):
        raise AppError(403, "forbidden", "Not allowed to view the schedule")
    stmt = (
        select(Assignment, ServiceRequest, User.full_name)
        .join(ServiceRequest, ServiceRequest.id == Assignment.request_id)
        .join(TechnicianProfile, TechnicianProfile.id == Assignment.technician_id)
        .join(User, User.id == TechnicianProfile.user_id)
        .where(
            Assignment.organization_id == ctx.organization_id,
            Assignment.start_at < end,
            Assignment.end_at > start,
            Assignment.status.not_in(
                [AssignmentStatus.DECLINED, AssignmentStatus.UNASSIGNED, AssignmentStatus.CANCELED]
            ),
        )
        .order_by(Assignment.start_at)
        .limit(1000)
    )
    if ctx.role == Role.TECHNICIAN:
        stmt = stmt.where(TechnicianProfile.user_id == ctx.user.id)
    if technician_id:
        stmt = stmt.where(Assignment.technician_id == technician_id)
    rows = db.execute(stmt).all()
    items = []
    for a, r, name in rows:
        clash = any(
            o is not a
            and o.technician_id == a.technician_id
            and o.active
            and a.active
            and o.start_at < a.end_at
            and a.start_at < o.end_at
            for o, _, _ in rows
        )
        items.append(
            ScheduleItem(
                assignment_id=a.id,
                request_id=r.id,
                request_number=r.number,
                title=r.title,
                request_status=r.status,
                technician_id=a.technician_id,
                technician_name=name,
                start_at=a.start_at,
                end_at=a.end_at,
                status=a.status,
                conflict=clash,
            )
        )
    return items


class SuggestionOut(BaseModel):
    technician_id: uuid.UUID
    technician_name: str
    start_at: datetime
    end_at: datetime
    in_preferred_window: bool


@router.get("/{request_id}/suggestions")
def suggestions(
    request_id: uuid.UUID,
    ctx: Staff,
    db: DB,
    days: Annotated[int, Query(ge=1, le=31)] = 14,
    limit: Annotated[int, Query(ge=1, le=20)] = 6,
) -> list[SuggestionOut]:
    """Earliest free slots of eligible technicians for the category's default duration.

    One slot per technician and day; honours availability, time off and active assignments.
    Slots inside the requester's preferred window come first."""
    req = request_or_404(db, ctx, request_id)
    cat = db.get_one(ServiceCategory, req.category_id)
    cal = load_calendar(db, ctx.organization_id)
    dur = timedelta(minutes=cat.default_duration_minutes)
    t = now()
    t0 = t.replace(second=0, microsecond=0) + timedelta(minutes=30 - t.minute % 30)
    horizon = t0 + timedelta(days=days)
    out: list[SuggestionOut] = []
    techs = db.scalars(
        select(TechnicianProfile).where(
            TechnicianProfile.organization_id == ctx.organization_id, TechnicianProfile.is_active
        )
    )
    for tech in techs:
        probe = check_slot(db, cal, tech, cat, t0, t0 + dur, ignore_request=req.id)
        if {"technician_inactive", "missing_skills"} & set(probe.reasons):
            continue
        windows: dict[int, list[TechnicianAvailability]] = {}
        for w in db.scalars(
            select(TechnicianAvailability).where(TechnicianAvailability.technician_id == tech.id)
        ):
            windows.setdefault(w.weekday, []).append(w)
        busy = [
            (a.start_at, a.end_at)
            for a in db.scalars(
                select(Assignment).where(
                    Assignment.technician_id == tech.id,
                    Assignment.active,
                    Assignment.end_at > t0,
                    Assignment.start_at < horizon,
                    Assignment.request_id != req.id,
                )
            )
        ]
        busy += [
            (o.start_at, o.end_at)
            for o in db.scalars(
                select(TechnicianTimeOff).where(
                    TechnicianTimeOff.technician_id == tech.id,
                    TechnicianTimeOff.end_at > t0,
                    TechnicianTimeOff.start_at < horizon,
                )
            )
        ]
        start_day = t0.astimezone(cal.tz).date()
        for n in range(days):
            day = start_day + timedelta(days=n)
            for w in sorted(windows.get(day.weekday(), []), key=lambda x: x.start_time):
                s = max(datetime.combine(day, w.start_time, cal.tz), t0)
                end = datetime.combine(day, w.end_time, cal.tz)
                while s + dur <= end:
                    clash = next((b for a, b in busy if a < s + dur and s < b), None)
                    if clash is None:
                        pref = bool(
                            req.preferred_start_at
                            and req.preferred_end_at
                            and req.preferred_start_at <= s
                            and s + dur <= req.preferred_end_at
                        )
                        out.append(
                            SuggestionOut(
                                technician_id=tech.id,
                                technician_name=probe.name,
                                start_at=s.astimezone(cal.tz),
                                end_at=(s + dur).astimezone(cal.tz),
                                in_preferred_window=pref,
                            )
                        )
                        break
                    s = max(s + timedelta(minutes=30), clash)
                else:
                    continue
                break
    out.sort(key=lambda x: (not x.in_preferred_window, x.start_at, x.technician_name))
    return out[:limit]
