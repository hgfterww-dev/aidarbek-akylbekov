"""Local scheduled jobs. Usage:
python -m app.jobs escalate [--now 2026-11-16T12:00:00+06:00]
python -m app.jobs generate-maintenance [--as-of 2026-11-30] [--org bishkek-fs]
"""

import argparse
import calendar
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.lifecycle import notify, staff_ids
from app.models import (
    Asset,
    AssetStatus,
    MaintenancePlan,
    Notification,
    Organization,
    Recurrence,
    RequestStatus,
    ServiceCategory,
    ServiceRequest,
)
from app.security import audit
from app.sla import BUDGET_MINUTES, load_calendar, schedule

S = RequestStatus
TERMINAL = [S.COMPLETED, S.CLOSED, S.CANCELED]
MAX_OCCURRENCES = 500


def escalate_overdue(db: Session, now: datetime, organization_id: uuid.UUID | None = None) -> list[uuid.UUID]:
    """Mark each newly overdue request once and notify staff. Safe to run repeatedly and concurrently."""
    stmt = (
        select(ServiceRequest.id, ServiceRequest.organization_id, ServiceRequest.title)
        .where(
            ServiceRequest.status.not_in(TERMINAL),
            ServiceRequest.sla_paused_at.is_(None),
            ServiceRequest.completed_at.is_(None),
            ServiceRequest.sla_due_at < now,
            ServiceRequest.escalated_at.is_(None),
        )
        .order_by(ServiceRequest.sla_due_at)
        .with_for_update(skip_locked=True)
    )
    if organization_id:
        stmt = stmt.where(ServiceRequest.organization_id == organization_id)
    done = []
    for rid, org, title in db.execute(stmt).all():
        db.execute(update(ServiceRequest).where(ServiceRequest.id == rid).values(escalated_at=now))
        for user in staff_ids(db, org):
            db.execute(
                insert(Notification)
                .values(
                    organization_id=org,
                    recipient_id=user,
                    kind="sla.overdue",
                    title=f"SLA overdue: {title}",
                    request_id=rid,
                    dedupe_key=f"sla-overdue:{rid}",
                )
                .on_conflict_do_nothing()
            )
        audit(
            db,
            "request.sla_escalated",
            "service_request",
            rid,
            organization_id=org,
            after={"escalated_at": now.isoformat()},
        )
        done.append(rid)
    db.commit()
    return done


def add_months(d: date, months: int, day: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    y, m = d.year + y, m + 1
    return date(y, m, min(day, calendar.monthrange(y, m)[1]))


def occurrences(plan: MaintenancePlan) -> Iterator[date]:
    for n in range(MAX_OCCURRENCES):
        if plan.recurrence == Recurrence.WEEKLY:
            yield plan.first_date + timedelta(weeks=n)
        else:
            yield add_months(plan.first_date, n, plan.first_date.day)


def next_occurrence(plan: MaintenancePlan, generated: set[date]) -> date | None:
    return next((d for d in occurrences(plan) if d not in generated), None)


@dataclass
class GenerationResult:
    created: list[uuid.UUID] = field(default_factory=list)
    existing: int = 0
    skipped_plans: dict[str, str] = field(default_factory=dict)


def generate_maintenance(
    db: Session,
    as_of: date,
    organization_id: uuid.UUID | None = None,
    actor_id: uuid.UUID | None = None,
    now: datetime | None = None,
) -> GenerationResult:
    """Create one request per due occurrence. UNIQUE(maintenance_plan_id, occurrence_date) + ON CONFLICT makes
    reruns and concurrent workers safe."""
    t = now or datetime.now(UTC)
    res = GenerationResult()
    stmt = select(MaintenancePlan).where(MaintenancePlan.is_enabled, MaintenancePlan.first_date <= as_of)
    if organization_id:
        stmt = stmt.where(MaintenancePlan.organization_id == organization_id)
    calendars = {}
    for plan in db.scalars(stmt.order_by(MaintenancePlan.created_at)).all():
        asset = db.get_one(Asset, plan.asset_id)
        category = db.get_one(ServiceCategory, plan.category_id)
        reason = (
            "asset_retired"
            if asset.status == AssetStatus.RETIRED
            else "category_disabled"
            if not category.is_enabled
            else "no_requester"
            if plan.created_by is None
            else None
        )
        if reason:
            res.skipped_plans[str(plan.id)] = reason
            continue
        cal = calendars.get(plan.organization_id) or load_calendar(db, plan.organization_id)
        calendars[plan.organization_id] = cal
        for day in occurrences(plan):
            if day > as_of:
                break
            req = ServiceRequest(sla_budget_minutes=BUDGET_MINUTES[plan.priority], sla_consumed_minutes=0)
            schedule(cal, req, t)
            title = f"{plan.title} — {day.isoformat()}"[:120]
            rid = db.scalar(
                insert(ServiceRequest)
                .values(
                    organization_id=plan.organization_id,
                    title=title,
                    description=plan.description,
                    category_id=plan.category_id,
                    property_id=asset.property_id,
                    asset_id=asset.id,
                    requester_id=plan.created_by,
                    priority=plan.priority,
                    sla_budget_minutes=req.sla_budget_minutes,
                    sla_due_at=req.sla_due_at,
                    sla_at_risk_at=req.sla_at_risk_at,
                    maintenance_plan_id=plan.id,
                    occurrence_date=day,
                    created_at=t,
                    updated_at=t,
                )
                .on_conflict_do_nothing(index_elements=["maintenance_plan_id", "occurrence_date"])
                .returning(ServiceRequest.id)
            )
            if rid is None:
                res.existing += 1
                continue
            res.created.append(rid)
            audit(
                db,
                "request.created",
                "service_request",
                rid,
                organization_id=plan.organization_id,
                actor_id=actor_id,
                after={
                    "status": S.SUBMITTED.value,
                    "priority": plan.priority.value,
                    "maintenance_plan_id": str(plan.id),
                    "occurrence_date": day.isoformat(),
                },
            )
            notify(
                db,
                plan.organization_id,
                staff_ids(db, plan.organization_id),
                "maintenance.generated",
                f"Preventive maintenance due: {title}",
                rid,
            )
    db.commit()
    return res


def org_today(db: Session, organization_id: uuid.UUID) -> date:
    return datetime.now(ZoneInfo(db.get_one(Organization, organization_id).timezone)).date()


def main() -> None:
    p = argparse.ArgumentParser(prog="python -m app.jobs")
    sub = p.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("escalate", help="Create SLA overdue escalations")
    e.add_argument("--now", type=datetime.fromisoformat)
    g = sub.add_parser("generate-maintenance", help="Generate preventive maintenance requests")
    g.add_argument("--as-of", type=date.fromisoformat, help="Default: today in each organization's timezone")
    g.add_argument("--org", help="Organization slug (default: all)")
    args = p.parse_args()
    with SessionLocal() as db:
        if args.cmd == "escalate":
            now = args.now or datetime.now(UTC)
            print(f"Escalated {len(escalate_overdue(db, now.astimezone(UTC)))} overdue request(s)")
            return
        orgs = db.scalars(
            select(Organization).where(
                Organization.is_active, *([Organization.slug == args.org] if args.org else [])
            )
        ).all()
        if not orgs:
            raise SystemExit(f"Unknown organization: {args.org}")
        for org in orgs:
            as_of = args.as_of or org_today(db, org.id)
            r = generate_maintenance(db, as_of, org.id)
            print(
                f"{org.slug}: as of {as_of} created {len(r.created)}, already existed {r.existing}, "
                f"skipped plans {r.skipped_plans or 0}"
            )


if __name__ == "__main__":
    main()
