import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.main import app
from app.models import (
    Asset,
    AssetServiceHistory,
    Assignment,
    AuditEvent,
    Estimate,
    EstimateStatus,
    EvidenceFile,
    FileKind,
    Notification,
    Organization,
    Role,
    ServiceCategory,
    TechnicianAvailability,
    TechnicianProfile,
    TechnicianSkill,
    TechnicianTimeOff,
)
from tests.conftest import grant, login, make_org, make_property, make_user, uid

TZ = ZoneInfo("Asia/Bishkek")


def slot(days: int = 7, hour: int = 10, minutes: int = 60) -> tuple[str, str]:
    d = date.today() + timedelta(days=days)
    start = datetime.combine(d, time(hour), TZ)
    return start.isoformat(), (start + timedelta(minutes=minutes)).isoformat()


@dataclass
class W:
    org: Organization
    cat: ServiceCategory
    prop: Any
    asset: Any
    requester: dict[str, str]
    dispatcher: dict[str, str]
    t1: dict[str, str]
    t2: dict[str, str]
    t3: dict[str, str]
    tech1: Any
    tech2: Any
    tech3: Any
    foreign: dict[str, str]


def tech(db: Session, org: Organization, skills: list[str]) -> tuple[Any, Any]:
    user = make_user(db, (org, Role.TECHNICIAN))
    t = TechnicianProfile(organization_id=org.id, user_id=user.id)
    db.add(t)
    db.flush()
    for s in skills:
        db.add(TechnicianSkill(organization_id=org.id, technician_id=t.id, skill=s))
    for wd in range(7):
        db.add(
            TechnicianAvailability(
                organization_id=org.id, technician_id=t.id, weekday=wd, start_time=time(8), end_time=time(20)
            )
        )
    return user, t.id


def world(client: TestClient, db: Session) -> W:
    org, other = make_org(db), make_org(db)
    cat = ServiceCategory(
        organization_id=org.id,
        name=f"Plumbing {uid()}",
        required_skills=["plumbing"],
        default_duration_minutes=60,
    )
    db.add(cat)
    prop = make_property(db, org)
    asset = Asset(organization_id=org.id, property_id=prop.id, code=f"A-{uid()}", name="Pump")
    db.add(asset)
    requester = make_user(db, (org, Role.REQUESTER))
    grant(db, requester, prop)
    dispatcher = make_user(db, (org, Role.DISPATCHER))
    foreign = make_user(db, (other, Role.DISPATCHER))
    (u1, t1), (u2, t2), (u3, t3) = (
        tech(db, org, ["plumbing"]),
        tech(db, org, ["electrical"]),
        tech(db, org, ["plumbing"]),
    )
    db.commit()
    return W(
        org,
        cat,
        prop.id,
        asset.id,
        login(client, requester),
        login(client, dispatcher),
        login(client, u1),
        login(client, u2),
        login(client, u3),
        t1,
        t2,
        t3,
        login(client, foreign),
    )


def new_request(client: TestClient, w: W, triage: bool = True, priority: str = "HIGH") -> str:
    r = client.post(
        "/api/v1/requests",
        headers=w.requester,
        json={
            "title": "Leaking pipe in kitchen",
            "description": "Water is dripping from the pipe under the sink.",
            "category_id": str(w.cat.id),
            "property_id": str(w.prop),
            "asset_id": str(w.asset),
            "priority": priority,
        },
    )
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    if triage:
        assert act(client, w.dispatcher, rid, "triage").status_code == 200
    return rid


def act(
    client: TestClient, h: dict[str, str], rid: str, action: str, body: Any = None, key: str | None = None
) -> Any:
    headers = {**h, **({"Idempotency-Key": key} if key else {})}
    return client.post(f"/api/v1/requests/{rid}/{action}", json=body, headers=headers)


def assign(
    client: TestClient, w: W, rid: str, technician: Any, window: tuple[str, str], key: str | None = None
) -> Any:
    return act(
        client,
        w.dispatcher,
        rid,
        "assign",
        {"technician_id": str(technician), "start_at": window[0], "end_at": window[1]},
        key,
    )


def add_completion_image(db: Session, w: W, rid: str) -> None:
    db.add(
        EvidenceFile(
            organization_id=w.org.id,
            request_id=rid,
            kind=FileKind.COMPLETION,
            storage_key=f"test/{uuid.uuid4()}.png",
            original_name="done.png",
            content_type="image/png",
            size_bytes=100,
            width=10,
            height=10,
            sha256="0" * 64,
        )
    )
    db.commit()


def test_request_to_closure(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w, triage=False)
    assert act(client, w.requester, rid, "triage").status_code == 403
    r = act(client, w.dispatcher, rid, "triage", {"reason": "Confirmed leak"})
    assert r.json()["status"] == "TRIAGED" and "assign" in r.json()["allowed_actions"]

    window = slot()
    cands = client.get(
        f"/api/v1/requests/{rid}/candidates?start_at={window[0].replace('+', '%2B')}"
        f"&end_at={window[1].replace('+', '%2B')}",
        headers=w.dispatcher,
    ).json()
    by_id = {c["technician_id"]: c for c in cands}
    assert by_id[str(w.tech1)]["eligible"]
    assert by_id[str(w.tech2)]["reasons"] == ["missing_skills"]

    r = assign(client, w, rid, w.tech1, window)
    assert r.status_code == 200 and r.json()["status"] == "SCHEDULED"
    assert r.json()["assignment"]["technician_id"] == str(w.tech1)
    assert act(client, w.t3, rid, "accept").status_code == 404
    assert act(client, w.t1, rid, "start").status_code == 409
    r = act(client, w.t1, rid, "accept")
    assert r.json()["status"] == "ACCEPTED" and "start" in r.json()["allowed_actions"]
    assert act(client, w.t1, rid, "start").json()["status"] == "IN_PROGRESS"
    note = {"completion_note": "Replaced the leaking joint and tested."}
    r = act(client, w.t1, rid, "complete", note)
    assert r.status_code == 422 and r.json()["code"] == "completion_image_required"
    assert act(client, w.t1, rid, "complete", {"completion_note": "short"}).status_code == 422
    add_completion_image(db, w, rid)
    r = act(client, w.t1, rid, "complete", note)
    assert r.json()["status"] == "COMPLETED" and r.json()["completed_at"]
    assert act(client, w.dispatcher, rid, "close").json()["code"] == "reason_required"
    r = act(client, w.requester, rid, "close")
    assert r.json()["status"] == "CLOSED" and r.json()["allowed_actions"] == []
    assert act(client, w.requester, rid, "cancel").status_code == 409

    events = db.scalars(
        select(AuditEvent.after)
        .where(AuditEvent.entity_id == rid, AuditEvent.action == "request.status_changed")
        .order_by(AuditEvent.created_at)
    ).all()
    assert [e["status"] for e in events if e] == [
        "TRIAGED",
        "SCHEDULED",
        "ACCEPTED",
        "IN_PROGRESS",
        "COMPLETED",
        "CLOSED",
    ]
    assert (
        db.scalar(
            select(func.count()).select_from(AssetServiceHistory).where(AssetServiceHistory.request_id == rid)
        )
        == 1
    )
    kinds = set(db.scalars(select(Notification.kind).where(Notification.request_id == rid)))
    assert {"assignment.created", "request.completed"} <= kinds
    assert db.scalar(select(Assignment.active).where(Assignment.request_id == rid)) is False


def test_schedule_rules(client: TestClient, db: Session) -> None:
    w = world(client, db)
    a, b, c = new_request(client, w), new_request(client, w), new_request(client, w)
    assert assign(client, w, a, w.tech1, slot(hour=10)).status_code == 200
    r = assign(client, w, b, w.tech1, slot(hour=10, minutes=90))
    assert r.status_code == 409 and r.json()["code"] == "schedule_conflict"
    assert r.json()["details"]["conflicting_request_ids"] == [a]
    assert assign(client, w, b, w.tech1, slot(hour=11)).status_code == 200

    def reason(window: tuple[str, str], technician: Any = w.tech3) -> Any:
        return assign(client, w, c, technician, window).json()

    assert reason(slot(hour=21))["details"]["reasons"] == ["outside_availability"]
    assert reason(slot(days=-1))["code"] == "invalid_appointment"
    assert reason(slot(minutes=15))["code"] == "invalid_appointment"
    assert reason(slot(), w.tech2)["details"]["missing_skills"] == ["plumbing"]
    assert reason(slot(), uuid.uuid4())["code"] == "invalid_reference"
    start = datetime.fromisoformat(slot(days=8)[0])
    db.add(
        TechnicianTimeOff(
            organization_id=w.org.id,
            technician_id=w.tech3,
            start_at=start - timedelta(hours=2),
            end_at=start + timedelta(hours=8),
        )
    )
    db.commit()
    assert reason(slot(days=8))["details"]["reasons"] == ["time_off"]
    db.execute(update(TechnicianProfile).where(TechnicianProfile.id == w.tech3).values(is_active=False))
    db.commit()
    assert "technician_inactive" in reason(slot(days=9))["details"]["reasons"]


def test_concurrent_overlapping_assignments(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rids = [new_request(client, w) for _ in range(2)]
    window = slot(hour=14)

    def go(rid: str) -> int:
        with TestClient(app) as c:
            return assign(c, w, rid, w.tech1, window).status_code

    with ThreadPoolExecutor(2) as pool:
        codes = sorted(pool.map(go, rids))
    assert codes == [200, 409]
    active = db.scalar(
        select(func.count())
        .select_from(Assignment)
        .where(Assignment.technician_id == w.tech1, Assignment.active)
    )
    assert active == 1


def test_decline_reschedule_unassign_keep_history(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    window = slot(hour=9)
    assign(client, w, rid, w.tech1, window)
    assert act(client, w.t1, rid, "decline", {"reason": "Sick today"}).json()["status"] == "TRIAGED"
    declined = select(Notification.id).where(
        Notification.request_id == rid, Notification.kind == "assignment.declined"
    )
    assert db.scalars(declined).first() is not None
    assert assign(client, w, rid, w.tech3, window).status_code == 200
    body = {
        "technician_id": str(w.tech1),
        "start_at": slot(hour=15)[0],
        "end_at": slot(hour=15)[1],
        "reason": "Moved",
    }
    r = act(client, w.dispatcher, rid, "reschedule", body)
    assert r.json()["status"] == "SCHEDULED" and r.json()["assignment"]["technician_id"] == str(w.tech1)
    assert (
        act(client, w.dispatcher, rid, "unassign", {"reason": "Customer postponed"}).json()["status"]
        == "TRIAGED"
    )
    statuses = sorted(db.scalars(select(Assignment.status).where(Assignment.request_id == rid)))
    assert statuses == ["DECLINED", "UNASSIGNED", "UNASSIGNED"]


def test_estimate_gates_start(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    assign(client, w, rid, w.tech1, slot(hour=12))
    act(client, w.t1, rid, "accept")
    est = Estimate(
        organization_id=w.org.id,
        request_id=rid,
        version=1,
        status=EstimateStatus.AWAITING_APPROVAL,
        labor_minutes=60,
        labor_rate=100000,
        labor_total=100000,
        total=100000,
    )
    db.add(est)
    db.commit()
    detail = client.get(f"/api/v1/requests/{rid}", headers=w.t1).json()
    assert "start" not in detail["allowed_actions"]
    r = act(client, w.t1, rid, "start")
    assert r.status_code == 409 and r.json()["code"] == "estimate_not_approved"
    db.execute(update(Estimate).where(Estimate.id == est.id).values(status=EstimateStatus.APPROVED))
    db.commit()
    assert act(client, w.t1, rid, "start").json()["status"] == "IN_PROGRESS"


def test_idempotent_assign(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    window = slot(hour=16)
    first = assign(client, w, rid, w.tech1, window, key="assign-key-1")
    again = assign(client, w, rid, w.tech1, window, key="assign-key-1")
    assert first.status_code == again.status_code == 200
    assert again.headers["Idempotent-Replay"] == "true" and again.json() == first.json()
    assert db.scalar(select(func.count()).select_from(Assignment).where(Assignment.request_id == rid)) == 1
    other = assign(client, w, rid, w.tech3, window, key="assign-key-1")
    assert other.status_code == 409 and other.json()["code"] == "idempotency_conflict"
    assert assign(client, w, rid, w.tech1, window).status_code == 409


def test_cancel_rules_and_slot_release(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w, triage=False)
    other = new_request(client, w)
    assert act(client, w.t1, rid, "cancel").status_code == 404
    act(client, w.dispatcher, rid, "triage")
    assert act(client, w.requester, rid, "cancel").status_code == 409
    window = slot(hour=13)
    assign(client, w, rid, w.tech1, window)
    assert act(client, w.dispatcher, rid, "cancel").json()["code"] == "reason_required"
    assert act(client, w.dispatcher, rid, "cancel", {"reason": "Duplicate"}).json()["status"] == "CANCELED"
    assert assign(client, w, other, w.tech1, window).status_code == 200


def test_priority_change_recalculates_sla(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w, priority="LOW")
    r = act(client, w.dispatcher, rid, "priority", {"priority": "HIGH", "reason": "Flooding risk"})
    assert r.json()["priority"] == "HIGH" and r.json()["sla"]["budget_minutes"] == 480
    ev = db.scalar(
        select(AuditEvent).where(AuditEvent.entity_id == rid, AuditEvent.action == "request.priority_changed")
    )
    assert ev is not None and ev.before and ev.before["priority"] == "LOW" and ev.after and ev.after["reason"]
    assert act(client, w.requester, rid, "priority", {"priority": "LOW", "reason": "nah"}).status_code == 403


def test_reopen_and_tenant_isolation(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    assert assign(client, w, rid, w.tech1, slot(hour=17)).status_code == 200
    act(client, w.t1, rid, "accept")
    act(client, w.t1, rid, "start")
    add_completion_image(db, w, rid)
    act(client, w.t1, rid, "complete", {"completion_note": "Fixed and verified the joint."})
    assert act(client, w.requester, rid, "reopen", {"reason": "Still leaking"}).json()["status"] == "REOPENED"
    assert act(client, w.dispatcher, rid, "triage").json()["status"] == "TRIAGED"
    assert act(client, w.foreign, rid, "cancel", {"reason": "hack"}).status_code == 404
    assert assign(client, w, rid, w.tech1, slot(hour=17)).status_code == 200
    r = client.get(
        f"/api/v1/schedule?from={slot()[0].replace('+', '%2B')}&to={slot(days=8)[0].replace('+', '%2B')}",
        headers=w.t3,
    )
    assert r.status_code == 200 and r.json() == []
    r = client.get(
        f"/api/v1/schedule?from={slot()[0].replace('+', '%2B')}&to={slot(days=8)[0].replace('+', '%2B')}",
        headers=w.dispatcher,
    )
    assert {i["request_id"] for i in r.json()} == {rid}
    assert (
        client.get(
            "/api/v1/schedule?from=2030-01-01T00:00:00Z&to=2030-03-01T00:00:00Z", headers=w.dispatcher
        ).status_code
        == 422
    )
