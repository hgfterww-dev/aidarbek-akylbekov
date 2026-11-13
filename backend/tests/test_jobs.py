from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.jobs import add_months, escalate_overdue, generate_maintenance
from app.models import (
    Asset,
    AssetStatus,
    AuditEvent,
    MaintenancePlan,
    Notification,
    Priority,
    ServiceRequest,
)
from app.security import now
from app.sla import DEFAULT_HOURS, Calendar, SlaState, pause, resume, schedule, sla_info
from tests.test_lifecycle import W, new_request, world

TZ = ZoneInfo("Asia/Bishkek")


def overdue_notifications(db: Session, rid: str) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(Notification.request_id == rid, Notification.kind == "sla.overdue")
        )
        or 0
    )


def test_escalation_happens_once(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid, paused, done = new_request(client, w), new_request(client, w), new_request(client, w)
    past = now() - timedelta(hours=1)
    db.execute(
        update(ServiceRequest).where(ServiceRequest.id.in_([rid, paused, done])).values(sla_due_at=past)
    )
    db.execute(update(ServiceRequest).where(ServiceRequest.id == paused).values(sla_paused_at=past))
    db.execute(update(ServiceRequest).where(ServiceRequest.id == done).values(completed_at=past))
    db.commit()

    first = escalate_overdue(db, now(), w.org.id)
    assert [str(x) for x in first] == [rid]
    assert escalate_overdue(db, now(), w.org.id) == []
    assert overdue_notifications(db, rid) == 1
    assert overdue_notifications(db, paused) == overdue_notifications(db, done) == 0
    assert db.scalars(
        select(AuditEvent).where(AuditEvent.entity_id == rid, AuditEvent.action == "request.sla_escalated")
    ).first()

    r = client.get("/api/v1/sla/summary", headers=w.dispatcher).json()
    assert (r["overdue"], r["paused"], r["escalated_open"]) == (1, 1, 1)
    assert client.get("/api/v1/sla/summary", headers=w.requester).status_code == 403
    assert client.post("/api/v1/sla/escalations/run", headers=w.dispatcher).json() == {
        "escalated_request_ids": []
    }


def test_concurrent_escalation_runs(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rids = [new_request(client, w) for _ in range(3)]
    db.execute(
        update(ServiceRequest)
        .where(ServiceRequest.id.in_(rids))
        .values(sla_due_at=now() - timedelta(minutes=5))
    )
    db.commit()

    def go(_: int) -> int:
        with SessionLocal() as s:
            return len(escalate_overdue(s, now(), w.org.id))

    with ThreadPoolExecutor(3) as pool:
        assert sum(pool.map(go, range(3))) == 3
    assert [overdue_notifications(db, r) for r in rids] == [1, 1, 1]


def test_e2e_sla_calendar_holiday_and_pause() -> None:
    cal = Calendar(TZ, DEFAULT_HOURS, frozenset({date(2026, 11, 16)}))
    req = ServiceRequest(priority=Priority.HIGH, sla_budget_minutes=480, sla_consumed_minutes=0)
    schedule(cal, req, datetime(2026, 11, 13, 17, 0, tzinfo=TZ))
    assert req.sla_due_at == datetime(2026, 11, 17, 16, 0, tzinfo=TZ)
    assert pause(cal, req, datetime(2026, 11, 17, 10, 0, tzinfo=TZ))
    assert req.sla_consumed_minutes == 120 and req.sla_due_at is None
    assert sla_info(cal, req, datetime(2026, 12, 1, tzinfo=TZ)).state == SlaState.ON_TRACK
    assert resume(cal, req, datetime(2026, 11, 18, 9, 0, tzinfo=TZ))
    assert req.sla_due_at == datetime(2026, 11, 18, 15, 0, tzinfo=TZ)
    assert sla_info(cal, req, datetime(2026, 11, 18, 15, 1, tzinfo=TZ)).state == SlaState.OVERDUE


def test_add_months_clamps() -> None:
    jan31 = date(2027, 1, 31)
    assert [add_months(jan31, n, 31) for n in range(4)] == [
        jan31,
        date(2027, 2, 28),
        date(2027, 3, 31),
        date(2027, 4, 30),
    ]


def plan_body(w: W, first: date, recurrence: str = "WEEKLY") -> dict[str, str]:
    return {
        "asset_id": str(w.asset),
        "category_id": str(w.cat.id),
        "title": "Pump inspection",
        "description": "Check seals, vibration and pressure of the pump.",
        "first_date": first.isoformat(),
        "recurrence": recurrence,
    }


def test_maintenance_generation(client: TestClient, db: Session) -> None:
    w = world(client, db)
    today = date.today()
    r = client.post(
        "/api/v1/maintenance-plans", json=plan_body(w, today - timedelta(days=14)), headers=w.dispatcher
    )
    assert r.status_code == 201 and r.json()["next_occurrence"] == (today - timedelta(days=14)).isoformat()
    plan_id = r.json()["id"]
    assert (
        client.post("/api/v1/maintenance-plans", json=plan_body(w, today), headers=w.requester).status_code
        == 403
    )

    gen = client.post(
        "/api/v1/maintenance-plans/generate", json={"as_of": today.isoformat()}, headers=w.dispatcher
    )
    assert len(gen.json()["created_request_ids"]) == 3
    again = client.post(
        "/api/v1/maintenance-plans/generate", json={"as_of": today.isoformat()}, headers=w.dispatcher
    ).json()
    assert again["created_request_ids"] == [] and again["already_existing"] == 3

    plan = client.get(f"/api/v1/maintenance-plans/{plan_id}", headers=w.dispatcher).json()
    assert sorted(g["occurrence_date"] for g in plan["generated"]) == [
        (today - timedelta(days=d)).isoformat() for d in (14, 7, 0)
    ]
    assert plan["next_occurrence"] == (today + timedelta(days=7)).isoformat()
    rid = gen.json()["created_request_ids"][0]
    detail = client.get(f"/api/v1/requests/{rid}", headers=w.dispatcher).json()
    assert detail["maintenance_plan_id"] == plan_id and detail["status"] == "SUBMITTED" and detail["asset"]

    client.patch(f"/api/v1/maintenance-plans/{plan_id}", json={"is_enabled": False}, headers=w.dispatcher)
    later = (today + timedelta(days=30)).isoformat()
    r = client.post("/api/v1/maintenance-plans/generate", json={"as_of": later}, headers=w.dispatcher).json()
    assert r["created_request_ids"] == []
    assert (
        client.get(f"/api/v1/maintenance-plans/{plan_id}", headers=w.dispatcher).json()["next_occurrence"]
        is None
    )
    assert (
        db.scalar(
            select(func.count())
            .select_from(ServiceRequest)
            .where(ServiceRequest.maintenance_plan_id == plan_id)
        )
        == 3
    )


def test_concurrent_generation_and_retired_asset(client: TestClient, db: Session) -> None:
    w = world(client, db)
    first = date.today() - timedelta(days=60)
    plan = client.post(
        "/api/v1/maintenance-plans", json=plan_body(w, first, "MONTHLY"), headers=w.dispatcher
    ).json()

    def go(_: int) -> int:
        with SessionLocal() as s:
            return len(generate_maintenance(s, date.today(), w.org.id).created)

    with ThreadPoolExecutor(3) as pool:
        created = sum(pool.map(go, range(3)))
    total = db.scalar(
        select(func.count())
        .select_from(ServiceRequest)
        .where(ServiceRequest.maintenance_plan_id == plan["id"])
    )
    assert created == total and total in (2, 3)

    db.execute(update(Asset).where(Asset.id == w.asset).values(status=AssetStatus.RETIRED))
    db.commit()
    r = generate_maintenance(db, date.today() + timedelta(days=90), w.org.id)
    assert r.created == [] and r.skipped_plans == {plan["id"]: "asset_retired"}
    assert (
        client.post(
            "/api/v1/maintenance-plans", json=plan_body(w, date.today()), headers=w.dispatcher
        ).json()["code"]
        == "asset_not_active"
    )
    assert client.get(f"/api/v1/maintenance-plans/{plan['id']}", headers=w.foreign).status_code == 404
    assert db.get(MaintenancePlan, plan["id"]) is not None
