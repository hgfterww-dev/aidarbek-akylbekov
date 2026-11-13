from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent, Role, TechnicianProfile
from tests.conftest import login, make_user, uid
from tests.test_lifecycle import W, assign, new_request, slot, world


def admin_of(client: TestClient, db: Session, w: W) -> tuple[dict[str, str], str]:
    u = make_user(db, (w.org, Role.ADMIN))
    db.commit()
    return login(client, u), str(u.id)


def test_staff_management(client: TestClient, db: Session) -> None:
    w = world(client, db)
    admin, admin_id = admin_of(client, db, w)
    email = f"new-{uid()}@example.test"
    body = {"email": email, "full_name": "New Tech", "role": "TECHNICIAN", "password": "long-enough-pass"}
    assert client.post("/api/v1/staff", json=body, headers=w.dispatcher).status_code == 403
    r = client.post("/api/v1/staff", json=body, headers=admin)
    assert r.status_code == 201 and r.json()["role"] == "TECHNICIAN"
    uid_ = r.json()["user_id"]
    assert db.scalar(select(TechnicianProfile).where(TechnicianProfile.user_id == uid_)) is not None
    assert client.post("/api/v1/staff", json=body, headers=admin).status_code == 409
    assert (
        client.post(
            "/api/v1/staff", json={**body, "email": "x@y.z", "password": None}, headers=admin
        ).status_code
        == 422
    )

    h = client.post(
        "/api/v1/auth/login", json={"email": email, "password": "long-enough-pass", "client": "mobile"}
    ).json()
    tech_h = {"Authorization": f"Bearer {h['token']}"}
    assert client.get("/api/v1/auth/me", headers=tech_h).status_code == 200

    r = client.patch(f"/api/v1/staff/{uid_}", json={"role": "DISPATCHER"}, headers=admin)
    assert r.json()["role"] == "DISPATCHER"
    r = client.patch(f"/api/v1/staff/{uid_}", json={"is_active": False}, headers=admin)
    assert r.json()["is_active"] is False
    assert client.get("/api/v1/auth/me", headers=tech_h).status_code == 401
    actions = set(db.scalars(select(AuditEvent.action).where(AuditEvent.organization_id == w.org.id)))
    assert {"membership.created", "membership.role_changed", "membership.deactivated"} <= actions
    assert (
        client.patch(f"/api/v1/staff/{admin_id}", json={"role": "REQUESTER"}, headers=admin).status_code
        == 403
    )
    assert client.patch(f"/api/v1/staff/{uid_}", json={"role": "ADMIN"}, headers=w.foreign).status_code == 403


def test_hours_holidays_settings(client: TestClient, db: Session) -> None:
    w = world(client, db)
    admin, _ = admin_of(client, db, w)
    hours = {
        "intervals": [
            {"weekday": 0, "opens_at": "09:00", "closes_at": "13:00"},
            {"weekday": 0, "opens_at": "14:00", "closes_at": "18:00"},
        ]
    }
    r = client.put("/api/v1/business-hours", json=hours, headers=admin)
    assert r.status_code == 200 and len(r.json()) == 2
    bad = {
        "intervals": [
            {"weekday": 0, "opens_at": "09:00", "closes_at": "13:00"},
            {"weekday": 0, "opens_at": "12:00", "closes_at": "18:00"},
        ]
    }
    assert client.put("/api/v1/business-hours", json=bad, headers=admin).status_code == 422
    assert client.put("/api/v1/business-hours", json=hours, headers=w.dispatcher).status_code == 403

    h = client.post("/api/v1/holidays", json={"day": "2030-01-07", "name": "Christmas"}, headers=admin)
    assert h.status_code == 201
    assert (
        client.post("/api/v1/holidays", json={"day": "2030-01-07", "name": "Dup"}, headers=admin).status_code
        == 409
    )
    assert [x["name"] for x in client.get("/api/v1/holidays", headers=w.dispatcher).json()] == ["Christmas"]
    assert client.delete(f"/api/v1/holidays/{h.json()['id']}", headers=w.foreign).status_code == 403
    assert client.delete(f"/api/v1/holidays/{h.json()['id']}", headers=admin).status_code == 204

    assert (
        client.patch(
            "/api/v1/organizations/current/settings", json={"timezone": "Mars/Base"}, headers=admin
        ).status_code
        == 422
    )
    r = client.patch("/api/v1/organizations/current/settings", json={"name": "Renamed Org"}, headers=admin)
    assert r.json()["name"] == "Renamed Org" and r.json()["timezone"] == "Asia/Bishkek"


def test_technicians_and_time_off(client: TestClient, db: Session) -> None:
    w = world(client, db)
    admin, _ = admin_of(client, db, w)
    techs = client.get("/api/v1/technicians", headers=w.dispatcher).json()
    assert {t["technician_id"] for t in techs} == {str(w.tech1), str(w.tech2), str(w.tech3)}
    assert client.get("/api/v1/technicians", headers=w.requester).status_code == 403
    r = client.patch(
        f"/api/v1/technicians/{w.tech2}",
        headers=admin,
        json={
            "skills": ["Plumbing", "electrical"],
            "availability": [{"weekday": 0, "start_time": "08:00", "end_time": "12:00"}],
        },
    )
    assert r.json()["skills"] == ["electrical", "plumbing"] and len(r.json()["availability"]) == 1
    start = datetime.fromisoformat(slot(days=3)[0])
    r = client.post(
        f"/api/v1/technicians/{w.tech1}/time-off",
        headers=w.dispatcher,
        json={"start_at": start.isoformat(), "end_at": (start + timedelta(hours=4)).isoformat()},
    )
    assert r.status_code == 201
    assert len(client.get(f"/api/v1/technicians/{w.tech1}/time-off", headers=w.dispatcher).json()) == 1
    assert (
        client.patch(f"/api/v1/technicians/{w.tech1}", json={"skills": []}, headers=w.foreign).status_code
        == 403
    )


def test_slot_suggestions(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    sug = client.get(f"/api/v1/requests/{rid}/suggestions?days=3", headers=w.dispatcher).json()
    assert sug and {s["technician_id"] for s in sug} <= {str(w.tech1), str(w.tech3)}
    first = next(s for s in sug if s["technician_id"] == str(w.tech1))
    assert assign(client, w, rid, w.tech1, (first["start_at"], first["end_at"])).status_code == 200

    other = new_request(client, w)
    again = client.get(f"/api/v1/requests/{other}/suggestions?days=3", headers=w.dispatcher).json()
    t1 = [s for s in again if s["technician_id"] == str(w.tech1)]
    fs, fe = datetime.fromisoformat(first["start_at"]), datetime.fromisoformat(first["end_at"])
    assert all(
        datetime.fromisoformat(s["start_at"]) >= fe or datetime.fromisoformat(s["end_at"]) <= fs for s in t1
    )
    assert client.get(f"/api/v1/requests/{rid}/suggestions", headers=w.requester).status_code == 403
