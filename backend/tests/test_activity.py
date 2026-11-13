from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.activity import Cursor, poll
from app.config import settings
from app.deps import Ctx
from app.models import OrganizationMembership, Role, User, UserSession
from app.security import now
from tests.conftest import login, make_org, make_user
from tests.test_lifecycle import act, assign, new_request, slot, world
from tests.test_notes import in_progress, upload


@pytest.fixture(autouse=True)
def uploads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))


def test_notifications_are_private(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    assign(client, w, rid, w.tech1, slot(hour=10))
    page = client.get("/api/v1/notifications", headers=w.t1).json()
    assert page["unread_count"] == 1 and page["items"][0]["kind"] == "assignment.created"
    nid = page["items"][0]["id"]
    assert client.get("/api/v1/notifications", headers=w.t3).json()["total"] == 0
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=w.t3).status_code == 404
    assert client.post(f"/api/v1/notifications/{nid}/read", headers=w.foreign).status_code == 404
    r = client.post(f"/api/v1/notifications/{nid}/read", headers=w.t1)
    assert r.status_code == 200 and r.json()["read_at"]
    assert client.get("/api/v1/notifications/unread-count", headers=w.t1).json() == {"unread_count": 0}

    act(client, w.t1, rid, "decline", {"reason": "Busy that day"})
    assert client.get("/api/v1/notifications?unread_only=true", headers=w.dispatcher).json()["total"] == 1
    assert client.post("/api/v1/notifications/read-all", headers=w.dispatcher).json() == {"updated": 1}
    assert client.get("/api/v1/notifications?page_size=500", headers=w.t1).status_code == 422


def test_activity_timeline_and_audit(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid, _ = in_progress(client, w, 11)
    client.post(
        f"/api/v1/requests/{rid}/notes",
        headers=w.dispatcher,
        json={"client_command_id": "act-note-int", "body": "Internal remark", "visibility": "INTERNAL"},
    )
    client.post(
        f"/api/v1/requests/{rid}/notes",
        headers=w.requester,
        json={"client_command_id": "act-note-pub", "body": "Thanks for coming"},
    )
    staff = [e["action"] for e in client.get(f"/api/v1/requests/{rid}/activity", headers=w.dispatcher).json()]
    assert (
        staff[0] == "request.created" and staff.count("note.created") == 2 and "assignment.created" in staff
    )
    seen = client.get(f"/api/v1/requests/{rid}/activity", headers=w.requester).json()
    assert [e["after"]["visibility"] for e in seen if e["action"] == "note.created"] == ["PUBLIC"]
    assert all(e["actor_name"] for e in seen)
    assert client.get(f"/api/v1/requests/{rid}/activity", headers=w.foreign).status_code == 404

    assert client.get("/api/v1/audit-events", headers=w.dispatcher).status_code == 403
    admin_user = make_user(db, (w.org, Role.ADMIN))
    db.commit()
    admin = login(client, admin_user)
    page = client.get("/api/v1/audit-events?action=request.&page_size=100", headers=admin).json()
    assert page["total"] > 0 and all(e["action"].startswith("request.") for e in page["items"])
    by_entity = client.get(f"/api/v1/audit-events?entity_id={rid}", headers=admin).json()
    assert by_entity["total"] >= 4
    assert (
        client.get(f"/api/v1/audit-events?entity_id={rid}", headers=login(client, foreign_admin(db))).json()[
            "total"
        ]
        == 0
    )


def foreign_admin(db: Session) -> User:
    u = make_user(db, (make_org(db), Role.ADMIN))
    db.commit()
    return u


def test_feedback(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid, _ = in_progress(client, w, 13)
    fb = {"rating": 5, "comment": "Great job"}
    assert client.post(f"/api/v1/requests/{rid}/feedback", json=fb, headers=w.requester).status_code == 409
    upload(client, w.t1, rid, "COMPLETION", "fb-compl-0001")
    act(client, w.t1, rid, "complete", {"completion_note": "All fixed and tested properly."})
    assert client.post(f"/api/v1/requests/{rid}/feedback", json=fb, headers=w.dispatcher).status_code == 403
    assert (
        client.post(f"/api/v1/requests/{rid}/feedback", json={"rating": 6}, headers=w.requester).status_code
        == 422
    )
    r = client.post(f"/api/v1/requests/{rid}/feedback", json=fb, headers=w.requester)
    assert r.status_code == 201
    assert client.post(f"/api/v1/requests/{rid}/feedback", json=fb, headers=w.requester).status_code == 409
    assert client.get(f"/api/v1/requests/{rid}/feedback", headers=w.dispatcher).json()["rating"] == 5
    kinds = [n["kind"] for n in client.get("/api/v1/notifications", headers=w.dispatcher).json()["items"]]
    assert "feedback.created" in kinds


def test_event_stream_is_scoped(client: TestClient, db: Session) -> None:
    w = world(client, db)
    since = quote((datetime.now(UTC) - timedelta(seconds=1)).isoformat())
    mine = new_request(client, w)
    other_user = make_user(db, (w.org, Role.REQUESTER))
    db.commit()
    other_h = login(client, other_user)
    new_request(client, w, triage=False)
    assign(client, w, mine, w.tech1, slot(hour=15))

    def stream(h: dict[str, str]) -> str:
        r = client.get(f"/api/v1/events?since={since}&timeout=1", headers=h)
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
        return r.text

    body = stream(w.requester)
    assert body.startswith("retry: 3000") and "event: ready" in body
    assert "event: request.status_changed" in body and mine in body and "event: reconnect" in body
    assert mine not in stream(other_h)
    tech = stream(w.t1)
    assert "event: notification" in tech and "assignment.created" in tech
    assert mine not in stream(w.foreign)
    assert client.get("/api/v1/events?timeout=1").status_code == 401


def test_stream_stops_on_revoked_session(client: TestClient, db: Session) -> None:
    w = world(client, db)
    del w
    org_user = db.scalar(select(UserSession).order_by(UserSession.created_at.desc()).limit(1))
    assert org_user is not None and org_user.organization_id is not None
    m = db.scalar(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == org_user.user_id,
            OrganizationMembership.organization_id == org_user.organization_id,
        )
    )
    assert m is not None
    ctx = Ctx(db.get_one(User, org_user.user_id), org_user, org_user.organization_id, m.role, m.id)
    assert poll(ctx, Cursor(now())) is not None
    org_user.revoked_at = now()
    db.commit()
    assert poll(ctx, Cursor(now())) is None
