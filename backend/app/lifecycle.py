import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.deps import Ctx
from app.errors import AppError, not_found
from app.models import (
    Assignment,
    AssignmentStatus,
    Estimate,
    EstimateStatus,
    Notification,
    OrganizationMembership,
    RequestStatus,
    Role,
    ServiceCategory,
    ServiceRequest,
    TechnicianAvailability,
    TechnicianProfile,
    TechnicianSkill,
    TechnicianTimeOff,
    User,
)
from app.security import audit
from app.sla import Calendar

S = RequestStatus
STAFF = (Role.DISPATCHER, Role.ADMIN)
MIN_APPOINTMENT = timedelta(minutes=30)


def notify(
    db: Session,
    org: uuid.UUID,
    recipients: list[uuid.UUID],
    kind: str,
    title: str,
    request_id: uuid.UUID | None = None,
    body: str = "",
) -> None:
    for r in dict.fromkeys(recipients):
        db.add(
            Notification(
                organization_id=org, recipient_id=r, kind=kind, title=title, body=body, request_id=request_id
            )
        )


def staff_ids(db: Session, org: uuid.UUID) -> list[uuid.UUID]:
    return list(
        db.scalars(
            select(OrganizationMembership.user_id)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(
                OrganizationMembership.organization_id == org,
                OrganizationMembership.is_active,
                OrganizationMembership.role.in_(STAFF),
                User.is_active,
            )
        )
    )


def active_assignment(db: Session, request_id: uuid.UUID) -> Assignment | None:
    return db.scalar(select(Assignment).where(Assignment.request_id == request_id, Assignment.active))


def tech_user_id(db: Session, technician_id: uuid.UUID) -> uuid.UUID:
    return db.get_one(TechnicianProfile, technician_id).user_id


def is_assigned_tech(db: Session, ctx: Ctx, request_id: uuid.UUID) -> bool:
    a = active_assignment(db, request_id)
    return ctx.role == Role.TECHNICIAN and a is not None and tech_user_id(db, a.technician_id) == ctx.user.id


def transition(
    db: Session,
    ctx: Ctx,
    req: ServiceRequest,
    expected: set[RequestStatus],
    to: RequestStatus,
    *,
    reason: str | None = None,
    values: dict[str, Any] | None = None,
) -> None:
    """Compare-and-set status change + audit in the caller's transaction. Wrong state -> 409."""
    before = req.status
    row = db.execute(
        update(ServiceRequest)
        .where(
            ServiceRequest.id == req.id,
            ServiceRequest.organization_id == ctx.organization_id,
            ServiceRequest.status.in_(expected),
        )
        .values(status=to, updated_at=func.now(), **(values or {}))
        .returning(ServiceRequest.id)
    ).first()
    if row is None:
        db.refresh(req)
        raise AppError(
            409,
            "invalid_transition",
            f"Cannot move request from {req.status} to {to}",
            {"from": req.status, "to": to, "allowed_from": sorted(expected)},
        )
    db.refresh(req)
    audit(
        db,
        "request.status_changed",
        "service_request",
        req.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        before={"status": before.value},
        after={"status": to.value, **({"reason": reason} if reason else {})},
    )


def estimate_blocks_start(db: Session, request_id: uuid.UUID) -> bool:
    """Work may start without any submitted estimate; otherwise the current one must be APPROVED."""
    current = db.scalar(
        select(Estimate.status)
        .where(
            Estimate.request_id == request_id,
            Estimate.status.in_(
                [EstimateStatus.AWAITING_APPROVAL, EstimateStatus.APPROVED, EstimateStatus.REJECTED]
            ),
        )
        .order_by(Estimate.version.desc())
        .limit(1)
    )
    return current is not None and current != EstimateStatus.APPROVED


@dataclass
class SlotCheck:
    technician: TechnicianProfile
    name: str
    skills: list[str]
    missing_skills: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    conflicts: list[uuid.UUID] = field(default_factory=list)


def check_slot(
    db: Session,
    cal: Calendar,
    tech: TechnicianProfile,
    category: ServiceCategory,
    start: datetime,
    end: datetime,
    ignore_request: uuid.UUID | None = None,
) -> SlotCheck:
    org = tech.organization_id
    user = db.get_one(User, tech.user_id)
    membership_ok = db.scalar(
        select(OrganizationMembership.id).where(
            OrganizationMembership.organization_id == org,
            OrganizationMembership.user_id == tech.user_id,
            OrganizationMembership.role == Role.TECHNICIAN,
            OrganizationMembership.is_active,
        )
    )
    skills = sorted(db.scalars(select(TechnicianSkill.skill).where(TechnicianSkill.technician_id == tech.id)))
    c = SlotCheck(tech, user.full_name, skills)
    if not (tech.is_active and user.is_active and membership_ok):
        c.reasons.append("technician_inactive")
    c.missing_skills = sorted(set(category.required_skills) - set(skills))
    if c.missing_skills:
        c.reasons.append("missing_skills")
    ls, le = start.astimezone(cal.tz), end.astimezone(cal.tz)
    windows = db.scalars(
        select(TechnicianAvailability).where(
            TechnicianAvailability.technician_id == tech.id, TechnicianAvailability.weekday == ls.weekday()
        )
    )
    fits = ls.date() == le.date() and any(
        w.start_time <= ls.time() and le.time() <= w.end_time for w in windows
    )
    if not fits:
        c.reasons.append("outside_availability")
    if db.scalar(
        select(TechnicianTimeOff.id)
        .where(
            TechnicianTimeOff.technician_id == tech.id,
            TechnicianTimeOff.start_at < end,
            TechnicianTimeOff.end_at > start,
        )
        .limit(1)
    ):
        c.reasons.append("time_off")
    stmt = select(Assignment.request_id).where(
        Assignment.technician_id == tech.id,
        Assignment.active,
        Assignment.start_at < end,
        Assignment.end_at > start,
    )
    if ignore_request:
        stmt = stmt.where(Assignment.request_id != ignore_request)
    c.conflicts = list(db.scalars(stmt))
    if c.conflicts:
        c.reasons.append("schedule_conflict")
    return c


def validate_window(start: datetime, end: datetime, now: datetime) -> None:
    if end - start < MIN_APPOINTMENT:
        raise AppError(422, "invalid_appointment", "Appointment must last at least 30 minutes")
    if start < now:
        raise AppError(422, "invalid_appointment", "Appointment cannot start in the past")


def ensure_slot(c: SlotCheck) -> None:
    if "schedule_conflict" in c.reasons and len(c.reasons) == 1:
        raise AppError(
            409,
            "schedule_conflict",
            "Technician already has an overlapping assignment",
            {"conflicting_request_ids": c.conflicts},
        )
    if c.reasons:
        raise AppError(
            422,
            "technician_not_eligible",
            "Technician is not eligible for this appointment",
            {
                "reasons": c.reasons,
                "missing_skills": c.missing_skills,
                "conflicting_request_ids": c.conflicts,
            },
        )


def get_tech(db: Session, org: uuid.UUID, technician_id: uuid.UUID) -> TechnicianProfile:
    tech = db.get(TechnicianProfile, technician_id)
    if tech is None or tech.organization_id != org:
        raise AppError(422, "invalid_reference", "Unknown technician_id", {"field": "technician_id"})
    return tech


def end_assignment(db: Session, a: Assignment, status: AssignmentStatus, reason: str | None = None) -> None:
    db.execute(
        update(Assignment)
        .where(Assignment.id == a.id)
        .values(active=False, status=status, ended_reason=reason, updated_at=func.now())
    )
    db.flush()


def request_or_404(db: Session, ctx: Ctx, request_id: uuid.UUID) -> ServiceRequest:
    req = db.get(ServiceRequest, request_id)
    if req is None or req.organization_id != ctx.organization_id:
        raise not_found("Request")
    if ctx.role == Role.REQUESTER and req.requester_id != ctx.user.id:
        raise not_found("Request")
    if ctx.role == Role.TECHNICIAN and not db.scalar(
        select(Assignment.id)
        .join(TechnicianProfile, TechnicianProfile.id == Assignment.technician_id)
        .where(
            Assignment.request_id == req.id,
            TechnicianProfile.user_id == ctx.user.id,
            Assignment.status.not_in([AssignmentStatus.DECLINED, AssignmentStatus.UNASSIGNED]),
        )
        .limit(1)
    ):
        raise not_found("Request")
    return req


def allowed_actions(db: Session, ctx: Ctx, req: ServiceRequest) -> list[str]:
    st, role = req.status, ctx.role
    staff = role in STAFF
    owner = role == Role.REQUESTER and req.requester_id == ctx.user.id
    tech = st in (S.SCHEDULED, S.ACCEPTED, S.IN_PROGRESS, S.BLOCKED) and is_assigned_tech(db, ctx, req.id)
    rules = [
        ("triage", staff and st in (S.SUBMITTED, S.REOPENED)),
        ("assign", staff and st == S.TRIAGED),
        ("reschedule", staff and st in (S.SCHEDULED, S.ACCEPTED)),
        ("unassign", staff and st in (S.SCHEDULED, S.ACCEPTED)),
        ("accept", tech and st == S.SCHEDULED),
        ("decline", tech and st in (S.SCHEDULED, S.ACCEPTED)),
        ("start", tech and st == S.ACCEPTED and not estimate_blocks_start(db, req.id)),
        ("block", tech and st == S.IN_PROGRESS),
        ("unblock", tech and st == S.BLOCKED),
        ("complete", tech and st == S.IN_PROGRESS),
        ("close", (owner or staff) and st == S.COMPLETED),
        ("reopen", owner and st == S.COMPLETED),
        ("cancel", (owner and st == S.SUBMITTED) or (staff and st in (S.SUBMITTED, S.TRIAGED, S.SCHEDULED))),
        ("change_priority", staff and st not in (S.COMPLETED, S.CLOSED, S.CANCELED)),
        ("change_category", staff and st not in (S.COMPLETED, S.CLOSED, S.CANCELED)),
    ]
    return [name for name, ok in rules if ok]
