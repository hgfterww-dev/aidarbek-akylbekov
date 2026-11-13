import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BusinessHours, Holiday, Organization, Priority, ServiceRequest

BUDGET_MINUTES = {Priority.HIGH: 8 * 60, Priority.NORMAL: 24 * 60, Priority.LOW: 48 * 60}
DEFAULT_HOURS = {d: [(time(9), time(18))] for d in range(5)}
MAX_DAYS = 3 * 366


class SlaState(StrEnum):
    ON_TRACK = "ON_TRACK"
    AT_RISK = "AT_RISK"
    OVERDUE = "OVERDUE"


@dataclass(frozen=True)
class Calendar:
    tz: ZoneInfo
    hours: dict[int, list[tuple[time, time]]]
    holidays: frozenset[date]

    def intervals(self, day: date) -> list[tuple[datetime, datetime]]:
        if day in self.holidays:
            return []
        return [
            (datetime.combine(day, a, self.tz), datetime.combine(day, b, self.tz))
            for a, b in self.hours.get(day.weekday(), [])
        ]


def load_calendar(db: Session, organization_id: uuid.UUID) -> Calendar:
    org = db.get_one(Organization, organization_id)
    hours: dict[int, list[tuple[time, time]]] = {}
    rows = db.scalars(
        select(BusinessHours)
        .where(BusinessHours.organization_id == organization_id)
        .order_by(BusinessHours.opens_at)
    )
    for h in rows:
        hours.setdefault(h.weekday, []).append((h.opens_at, h.closes_at))
    days = db.scalars(select(Holiday.day).where(Holiday.organization_id == organization_id))
    return Calendar(ZoneInfo(org.timezone), hours or DEFAULT_HOURS, frozenset(days))


def add_business_time(cal: Calendar, start: datetime, amount: timedelta) -> datetime:
    if not any(cal.hours.values()):
        raise ValueError("calendar has no business hours")
    if amount < timedelta():
        return _sub_business_time(cal, start, -amount)
    remaining = amount
    day = start.astimezone(cal.tz).date()
    for _ in range(MAX_DAYS):
        for a, b in cal.intervals(day):
            seg = max(a, start)
            if seg >= b:
                continue
            if remaining <= b - seg:
                return (seg + remaining).astimezone(UTC)
            remaining -= b - seg
        day += timedelta(days=1)
    raise ValueError("business time out of range")


def _sub_business_time(cal: Calendar, start: datetime, amount: timedelta) -> datetime:
    remaining = amount
    day = start.astimezone(cal.tz).date()
    for _ in range(MAX_DAYS):
        for a, b in reversed(cal.intervals(day)):
            seg = min(b, start)
            if seg <= a:
                continue
            if remaining <= seg - a:
                return (seg - remaining).astimezone(UTC)
            remaining -= seg - a
        day -= timedelta(days=1)
    raise ValueError("business time out of range")


def business_time_between(cal: Calendar, a: datetime, b: datetime) -> timedelta:
    if b < a:
        return -business_time_between(cal, b, a)
    total = timedelta()
    day = a.astimezone(cal.tz).date()
    last = b.astimezone(cal.tz).date()
    while day <= last:
        for s, e in cal.intervals(day):
            lo, hi = max(s, a), min(e, b)
            if hi > lo:
                total += hi - lo
        day += timedelta(days=1)
    return total


def schedule(cal: Calendar, req: ServiceRequest, start: datetime) -> None:
    left = timedelta(minutes=req.sla_budget_minutes - req.sla_consumed_minutes)
    risk = timedelta(minutes=req.sla_budget_minutes * 0.25)
    req.sla_due_at = add_business_time(cal, start, left)
    req.sla_at_risk_at = add_business_time(cal, start, max(left - risk, timedelta()))


def pause(cal: Calendar, req: ServiceRequest, t: datetime) -> bool:
    if req.sla_paused_at is not None or req.sla_due_at is None or req.completed_at is not None:
        return False
    left = int(business_time_between(cal, t, req.sla_due_at).total_seconds() // 60)
    req.sla_consumed_minutes = req.sla_budget_minutes - left
    req.sla_paused_at = t
    req.sla_due_at = req.sla_at_risk_at = None
    return True


def resume(cal: Calendar, req: ServiceRequest, t: datetime) -> bool:
    if req.sla_paused_at is None:
        return False
    req.sla_paused_at = None
    schedule(cal, req, t)
    return True


@dataclass(frozen=True)
class SlaInfo:
    budget_minutes: int
    due_at: datetime | None
    remaining_minutes: int
    state: SlaState
    paused: bool


def sla_info(cal: Calendar, req: ServiceRequest, now: datetime) -> SlaInfo:
    budget = req.sla_budget_minutes
    if req.sla_paused_at is not None or req.sla_due_at is None:
        remaining = budget - req.sla_consumed_minutes
        overdue, at_risk = remaining < 0, remaining <= budget * 0.25
    else:
        ref = req.completed_at or req.closed_at or now
        remaining = int(business_time_between(cal, ref, req.sla_due_at).total_seconds() // 60)
        overdue = ref > req.sla_due_at
        at_risk = req.sla_at_risk_at is not None and ref >= req.sla_at_risk_at
    state = SlaState.OVERDUE if overdue else SlaState.AT_RISK if at_risk else SlaState.ON_TRACK
    return SlaInfo(budget, req.sla_due_at, remaining, state, req.sla_paused_at is not None)
