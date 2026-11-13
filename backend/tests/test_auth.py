from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AuditEvent, Role, UserSession
from app.security import now
from tests.conftest import PASSWORD, login, make_org, make_user


def test_login_me_logout(client: TestClient, db: Session) -> None:
    org = make_org(db)
    user = make_user(db, (org, Role.DISPATCHER))
    db.commit()
    r = client.post(
        "/api/v1/auth/login", json={"email": user.email.upper(), "password": PASSWORD, "client": "mobile"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["current_organization_id"] == str(org.id)
    assert body["current_role"] == "DISPATCHER"
    assert body["token"] and body["csrf_token"] is None and not r.cookies.get("fixflow_session")
    h = {"Authorization": f"Bearer {body['token']}"}
    assert client.get("/api/v1/auth/me", headers=h).json()["user"]["email"] == user.email
    assert client.post("/api/v1/auth/logout", headers=h).status_code == 204
    r = client.get("/api/v1/auth/me", headers=h)
    assert r.status_code == 401
    assert r.json()["code"] == "session_expired"


def test_cookie_session(client: TestClient, db: Session) -> None:
    org = make_org(db)
    user = make_user(db, (org, Role.REQUESTER))
    db.commit()
    client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    assert client.get("/api/v1/auth/me").status_code == 200


def test_bad_password_is_audited(client: TestClient, db: Session) -> None:
    org = make_org(db)
    user = make_user(db, (org, Role.REQUESTER))
    db.commit()
    r = client.post("/api/v1/auth/login", json={"email": user.email, "password": "wrong-password"})
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"
    event = db.scalar(select(AuditEvent).where(AuditEvent.entity_id == str(user.id)))
    assert event is not None and event.action == "auth.login_failed"
    assert "wrong-password" not in str(event.after)


def test_inactive_user_cannot_login(client: TestClient, db: Session) -> None:
    org = make_org(db)
    user = make_user(db, (org, Role.REQUESTER), active=False)
    db.commit()
    r = client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    assert r.status_code == 401


def test_missing_and_expired_session(client: TestClient, db: Session) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    org = make_org(db)
    user = make_user(db, (org, Role.REQUESTER))
    db.commit()
    h = login(client, user)
    s = db.scalar(select(UserSession).where(UserSession.user_id == user.id))
    assert s is not None
    s.expires_at = now() - timedelta(seconds=1)
    db.commit()
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401


def test_multi_org_requires_explicit_selection(client: TestClient, db: Session) -> None:
    a, b, other = make_org(db), make_org(db), make_org(db)
    user = make_user(db, (a, Role.ADMIN), (b, Role.REQUESTER))
    db.commit()
    h = login(client, user)
    r = client.get("/api/v1/organizations/current", headers=h)
    assert r.status_code == 403
    assert r.json()["code"] == "organization_not_selected"

    r = client.post("/api/v1/auth/organization", json={"organization_id": str(other.id)}, headers=h)
    assert r.status_code == 403

    r = client.post("/api/v1/auth/organization", json={"organization_id": str(b.id)}, headers=h)
    assert r.status_code == 200 and r.json()["current_role"] == "REQUESTER"
    assert client.get("/api/v1/organizations/current", headers=h).json()["id"] == str(b.id)
    assert client.get("/api/v1/staff", headers=h).status_code == 403

    client.post("/api/v1/auth/organization", json={"organization_id": str(a.id)}, headers=h)
    assert client.get("/api/v1/staff", headers=h).status_code == 200


def test_validation_error_shape(client: TestClient) -> None:
    r = client.post("/api/v1/auth/login", json={"email": "x"})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error"
    assert isinstance(r.json()["details"], list)
