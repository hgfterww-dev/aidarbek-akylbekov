from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.models import Priority, ServiceRequest
from app.sla import (
    BUDGET_MINUTES,
    DEFAULT_HOURS,
    Calendar,
    SlaState,
    add_business_time,
    business_time_between,
    schedule,
    sla_info,
)

TZ = ZoneInfo("Asia/Bishkek")
CAL = Calendar(TZ, DEFAULT_HOURS, frozenset())
FRI_17 = datetime(2026, 11, 13, 17, 0, tzinfo=TZ)


def local(dt: datetime) -> datetime:
    return dt.astimezone(TZ)


def test_friday_evening_rolls_over_weekend() -> None:
    due = add_business_time(CAL, FRI_17, timedelta(hours=8))
    assert local(due) == datetime(2026, 11, 16, 16, 0, tzinfo=TZ)


def test_holiday_is_skipped() -> None:
    cal = Calendar(TZ, DEFAULT_HOURS, frozenset({date(2026, 11, 16)}))
    assert local(add_business_time(cal, FRI_17, timedelta(hours=8))) == datetime(
        2026, 11, 17, 16, 0, tzinfo=TZ
    )


def test_start_outside_hours_and_lunch_free_day() -> None:
    sat = datetime(2026, 11, 14, 12, 0, tzinfo=TZ)
    assert local(add_business_time(CAL, sat, timedelta(hours=9))) == datetime(2026, 11, 16, 18, 0, tzinfo=TZ)
    early = datetime(2026, 11, 16, 6, 0, tzinfo=TZ)
    assert local(add_business_time(CAL, early, timedelta(hours=1))) == datetime(
        2026, 11, 16, 10, 0, tzinfo=TZ
    )


def test_business_time_between_is_signed_and_skips_weekend() -> None:
    mon = datetime(2026, 11, 16, 10, 0, tzinfo=TZ)
    assert business_time_between(CAL, FRI_17, mon) == timedelta(hours=2)
    assert business_time_between(CAL, mon, FRI_17) == -timedelta(hours=2)


def test_states() -> None:
    req = ServiceRequest(
        priority=Priority.HIGH, sla_budget_minutes=BUDGET_MINUTES[Priority.HIGH], sla_consumed_minutes=0
    )
    schedule(CAL, req, FRI_17)
    assert req.sla_at_risk_at is not None and local(req.sla_at_risk_at) == datetime(
        2026, 11, 16, 14, 0, tzinfo=TZ
    )
    assert sla_info(CAL, req, FRI_17).state == SlaState.ON_TRACK
    assert sla_info(CAL, req, req.sla_at_risk_at).state == SlaState.AT_RISK
    late = sla_info(CAL, req, datetime(2026, 11, 16, 17, 0, tzinfo=TZ))
    assert late.state == SlaState.OVERDUE and late.remaining_minutes == -60


def test_completed_request_keeps_outcome() -> None:
    req = ServiceRequest(sla_budget_minutes=480, sla_consumed_minutes=0)
    schedule(CAL, req, FRI_17)
    req.completed_at = datetime(2026, 11, 16, 9, 30, tzinfo=TZ)
    assert sla_info(CAL, req, datetime(2027, 1, 1, tzinfo=TZ)).state == SlaState.ON_TRACK


def test_paused_request_uses_consumed_budget() -> None:
    req = ServiceRequest(sla_budget_minutes=480, sla_consumed_minutes=420, sla_paused_at=FRI_17)
    info = sla_info(CAL, req, datetime(2027, 1, 1, tzinfo=TZ))
    assert info.paused and info.remaining_minutes == 60 and info.state == SlaState.AT_RISK
