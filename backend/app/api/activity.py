import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Query
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.api.requests import visible
from app.crud import Page, PageParams, like
from app.db import SessionLocal
from app.deps import DB, Admin, Ctx, Member
from app.errors import AppError, not_found
from app.lifecycle import S, notify, request_or_404, staff_ids
from app.models import (
    AuditEvent,
    Feedback,
    Notification,
    OrganizationMembership,
    Role,
    ServiceRequest,
    User,
    UserSession,
)
from app.security import audit, now

router = APIRouter(tags=["notifications", "activity", "audit"])
Pg = Annotated[PageParams, Query()]

REQUESTER_ACTIONS = {
    "request.created",
    "request.status_changed",
    "request.priority_changed",
    "request.category_changed",
    "assignment.created",
    "estimate.submitted",
    "estimate.approved",
    "estimate.rejected",
    "estimate.withdrawn",
    "note.created",
    "material.consumed",
    "feedback.created",
}
STREAM_ACTIONS = REQUESTER_ACTIONS | {"request.sla_escalated", "request.duplicate_linked", "file.uploaded"}
POLL_SECONDS = 1.0
HEARTBEAT_SECONDS = 15
LOOKBACK = timedelta(seconds=5)


# Notifications


class NotificationOut(BaseModel):
    id: uuid.UUID
    kind: str
    title: str
    body: str
    request_id: uuid.UUID | None
    read_at: datetime | None
    created_at: datetime


class NotificationPage(Page[NotificationOut]):
    unread_count: int


def mine(ctx: Ctx) -> list[Any]:
    return [Notification.organization_id == ctx.organization_id, Notification.recipient_id == ctx.user.id]


def unread(db: Session, ctx: Ctx) -> int:
    return (
        db.scalar(
            select(func.count()).select_from(Notification).where(*mine(ctx), Notification.read_at.is_(None))
        )
        or 0
    )


def n_out(n: Notification) -> NotificationOut:
    return NotificationOut(
        id=n.id,
        kind=n.kind,
        title=n.title,
        body=n.body,
        request_id=n.request_id,
        read_at=n.read_at,
        created_at=n.created_at,
    )


@router.get("/notifications")
def list_notifications(ctx: Member, db: DB, p: Pg, unread_only: bool = False) -> NotificationPage:
    stmt = select(Notification).where(*mine(ctx))
    if unread_only:
        stmt = stmt.where(Notification.read_at.is_(None))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Notification.created_at.desc(), Notification.id)
        .limit(p.page_size)
        .offset((p.page - 1) * p.page_size)
    )
    return NotificationPage(
        items=[n_out(n) for n in rows],
        total=total,
        page=p.page,
        page_size=p.page_size,
        unread_count=unread(db, ctx),
    )


@router.get("/notifications/unread-count")
def unread_count(ctx: Member, db: DB) -> dict[str, int]:
    return {"unread_count": unread(db, ctx)}


@router.post("/notifications/{notification_id}/read")
def mark_read(notification_id: uuid.UUID, ctx: Member, db: DB) -> NotificationOut:
    db.execute(
        update(Notification)
        .where(Notification.id == notification_id, *mine(ctx), Notification.read_at.is_(None))
        .values(read_at=func.now())
    )
    db.commit()
    n = db.scalar(select(Notification).where(Notification.id == notification_id, *mine(ctx)))
    if n is None:
        raise not_found("Notification")
    return n_out(n)


@router.post("/notifications/read-all")
def mark_all_read(ctx: Member, db: DB) -> dict[str, int]:
    ids = db.scalars(
        update(Notification)
        .where(*mine(ctx), Notification.read_at.is_(None))
        .values(read_at=func.now())
        .returning(Notification.id)
    ).all()
    db.commit()
    return {"updated": len(ids)}


# Activity and audit


class ActivityOut(BaseModel):
    id: uuid.UUID
    at: datetime
    action: str
    entity_type: str
    entity_id: str | None
    actor_id: uuid.UUID | None
    actor_name: str | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None


def related_to(request_id: uuid.UUID) -> Any:
    return or_(
        (AuditEvent.entity_type == "service_request") & (AuditEvent.entity_id == str(request_id)),
        AuditEvent.after["request_id"].astext == str(request_id),
    )


def activity_out(db: Session, events: list[AuditEvent]) -> list[ActivityOut]:
    names = {
        u.id: u.full_name for u in db.scalars(select(User).where(User.id.in_({e.actor_id for e in events})))
    }
    return [
        ActivityOut(
            id=e.id,
            at=e.created_at,
            action=e.action,
            entity_type=e.entity_type,
            entity_id=e.entity_id,
            actor_id=e.actor_id,
            actor_name=names.get(e.actor_id) if e.actor_id else None,
            before=e.before,
            after=e.after,
        )
        for e in events
    ]


def requester_may_see(e: AuditEvent) -> bool:
    if e.action not in REQUESTER_ACTIONS:
        return False
    return e.action != "note.created" or (e.after or {}).get("visibility") == "PUBLIC"


@router.get("/requests/{request_id}/activity")
def request_activity(request_id: uuid.UUID, ctx: Member, db: DB) -> list[ActivityOut]:
    req = request_or_404(db, ctx, request_id)
    events = list(
        db.scalars(
            select(AuditEvent)
            .where(AuditEvent.organization_id == ctx.organization_id, related_to(req.id))
            .order_by(AuditEvent.created_at, AuditEvent.id)
            .limit(1000)
        )
    )
    if ctx.role == Role.REQUESTER:
        events = [e for e in events if requester_may_see(e)]
    return activity_out(db, events)


@router.get("/audit-events")
def audit_events(
    ctx: Admin,
    db: DB,
    p: Pg,
    action: Annotated[str | None, Query(max_length=64)] = None,
    entity_type: Annotated[str | None, Query(max_length=64)] = None,
    entity_id: Annotated[str | None, Query(max_length=64)] = None,
    actor_id: uuid.UUID | None = None,
    start: Annotated[AwareDatetime | None, Query(alias="from")] = None,
    end: Annotated[AwareDatetime | None, Query(alias="to")] = None,
) -> Page[ActivityOut]:
    stmt = select(AuditEvent).where(AuditEvent.organization_id == ctx.organization_id)
    if action:
        stmt = stmt.where(AuditEvent.action.like(like(action)[1:]))
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditEvent.entity_id == entity_id)
    if actor_id:
        stmt = stmt.where(AuditEvent.actor_id == actor_id)
    if start:
        stmt = stmt.where(AuditEvent.created_at >= start)
    if end:
        stmt = stmt.where(AuditEvent.created_at < end)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(
        db.scalars(
            stmt.order_by(AuditEvent.created_at.desc(), AuditEvent.id)
            .limit(p.page_size)
            .offset((p.page - 1) * p.page_size)
        )
    )
    return Page(items=activity_out(db, rows), total=total, page=p.page, page_size=p.page_size)


# Feedback


class FeedbackIn(BaseModel):
    rating: Annotated[int, Field(ge=1, le=5)]
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class FeedbackOut(BaseModel):
    id: uuid.UUID
    request_id: uuid.UUID
    rating: int
    comment: str
    created_at: datetime


@router.post("/requests/{request_id}/feedback", status_code=201)
def give_feedback(request_id: uuid.UUID, body: FeedbackIn, ctx: Member, db: DB) -> FeedbackOut:
    req = request_or_404(db, ctx, request_id)
    if ctx.role != Role.REQUESTER:
        raise AppError(403, "forbidden", "Only the requester can leave feedback")
    if req.status not in (S.COMPLETED, S.CLOSED):
        raise AppError(409, "invalid_state", "Feedback is possible after completion")
    f = Feedback(
        organization_id=ctx.organization_id, request_id=req.id, requester_id=ctx.user.id, **body.model_dump()
    )
    db.add(f)
    db.flush()
    audit(
        db,
        "feedback.created",
        "feedback",
        f.id,
        organization_id=ctx.organization_id,
        actor_id=ctx.user.id,
        after={"request_id": str(req.id), "rating": body.rating},
    )
    notify(
        db,
        ctx.organization_id,
        staff_ids(db, ctx.organization_id),
        "feedback.created",
        f"Feedback {body.rating}/5: {req.title}",
        req.id,
    )
    db.commit()
    return FeedbackOut(
        id=f.id, request_id=f.request_id, rating=f.rating, comment=f.comment, created_at=f.created_at
    )


@router.get("/requests/{request_id}/feedback")
def get_feedback(request_id: uuid.UUID, ctx: Member, db: DB) -> FeedbackOut:
    req = request_or_404(db, ctx, request_id)
    f = db.scalar(select(Feedback).where(Feedback.request_id == req.id))
    if f is None:
        raise not_found("Feedback")
    return FeedbackOut(
        id=f.id, request_id=f.request_id, rating=f.rating, comment=f.comment, created_at=f.created_at
    )


# Live updates (SSE). Polls the database so it works across workers and restarts; clients must re-fetch
# canonical state after reconnecting.


@dataclass
class Cursor:
    at: datetime
    seen: dict[uuid.UUID, datetime] = field(default_factory=dict)

    def fresh(self, id_: uuid.UUID, at: datetime) -> bool:
        if id_ in self.seen:
            return False
        self.seen[id_] = at
        self.at = max(self.at, at)
        return True

    def prune(self) -> None:
        horizon = self.at - LOOKBACK * 2
        self.seen = {k: v for k, v in self.seen.items() if v >= horizon}


def sse(event: str, data: dict[str, Any], id_: uuid.UUID | None = None) -> str:
    head = f"id: {id_}\n" if id_ else ""
    return f"{head}event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def still_valid(db: Session, ctx: Ctx) -> bool:
    s = db.get(UserSession, ctx.session.id)
    if (
        s is None
        or s.revoked_at is not None
        or s.expires_at <= now()
        or s.organization_id != ctx.organization_id
    ):
        return False
    return (
        db.scalar(
            select(OrganizationMembership.id)
            .join(User, User.id == OrganizationMembership.user_id)
            .where(
                OrganizationMembership.id == ctx.membership_id,
                OrganizationMembership.is_active,
                User.is_active,
            )
        )
        is not None
    )


def poll(ctx: Ctx, cur: Cursor) -> list[str] | None:
    with SessionLocal() as db:
        if not still_valid(db, ctx):
            return None
        since = cur.at - LOOKBACK
        events = list(
            db.scalars(
                select(AuditEvent)
                .where(
                    AuditEvent.organization_id == ctx.organization_id,
                    AuditEvent.created_at > since,
                    AuditEvent.action.in_(STREAM_ACTIONS),
                )
                .order_by(AuditEvent.created_at)
                .limit(500)
            )
        )
        events = [e for e in events if e.id not in cur.seen]

        def request_of(e: AuditEvent) -> str | None:
            return e.entity_id if e.entity_type == "service_request" else (e.after or {}).get("request_id")

        ids = {r for e in events if (r := request_of(e))}
        allowed = set()
        if ids:
            rows = db.scalars(
                visible(select(ServiceRequest.id), ctx).where(
                    ServiceRequest.id.in_([uuid.UUID(i) for i in ids])
                )
            )
            allowed = {str(r) for r in rows}
        out = []
        for e in events:
            cur.fresh(e.id, e.created_at)
            rid = request_of(e)
            if rid not in allowed or (ctx.role == Role.REQUESTER and not requester_may_see(e)):
                continue
            data = {"request_id": rid, "action": e.action, "at": e.created_at.isoformat()}
            if e.action == "request.status_changed":
                data["status"] = (e.after or {}).get("status")
            out.append(sse(e.action, data, e.id))
        notes = db.scalars(
            select(Notification)
            .where(*mine(ctx), Notification.created_at > since)
            .order_by(Notification.created_at)
            .limit(200)
        )
        for n in notes:
            if cur.fresh(n.id, n.created_at):
                out.append(sse("notification", n_out(n).model_dump(mode="json"), n.id))
        cur.prune()
        return out


@router.get("/events", response_class=StreamingResponse)
async def events(
    ctx: Member,
    db: DB,
    since: AwareDatetime | None = None,
    timeout: Annotated[int, Query(ge=1, le=3600)] = 300,
) -> StreamingResponse:
    db_now = db.scalar(select(func.now()))
    assert db_now is not None
    start = max(since, db_now - timedelta(hours=1)) if since else db_now
    db.close()

    async def gen() -> AsyncIterator[str]:
        cur = Cursor(start)
        yield "retry: 3000\n" + sse(
            "ready", {"organization_id": str(ctx.organization_id), "since": start.isoformat()}
        )
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        last_beat = loop.time()
        while loop.time() < deadline:
            chunk = await run_in_threadpool(poll, ctx, cur)
            if chunk is None:
                yield sse("session_expired", {})
                return
            for item in chunk:
                yield item
            if loop.time() - last_beat > HEARTBEAT_SECONDS:
                last_beat = loop.time()
                yield ": ping\n\n"
            await asyncio.sleep(POLL_SECONDS)
        yield sse("reconnect", {})

    return StreamingResponse(
        gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
