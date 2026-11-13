import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Role
from tests.conftest import PASSWORD, make_org, make_user, uid


def test_web_login_uses_cookie_and_csrf(client: TestClient, db: Session) -> None:
    org = make_org(db)
    user = make_user(db, (org, Role.ADMIN))
    db.commit()
    r = client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    body = r.json()
    assert body["token"] is None and body["csrf_token"]
    assert r.cookies.get("fixflow_session") and r.cookies.get("fixflow_csrf") == body["csrf_token"]
    assert "httponly" in r.headers.get_list("set-cookie")[0].lower()
    assert client.get("/api/v1/auth/me").status_code == 200

    new_prop = {"name": "HQ", "address": "Bishkek, Chui 1"}
    r = client.post("/api/v1/properties", json=new_prop)
    assert r.status_code == 403 and r.json()["code"] == "csrf_failed"
    assert (
        client.post("/api/v1/properties", json=new_prop, headers={"X-CSRF-Token": "x" * 40}).status_code
        == 403
    )
    ok = client.post("/api/v1/properties", json=new_prop, headers={"X-CSRF-Token": body["csrf_token"]})
    assert ok.status_code == 201
    assert client.post("/api/v1/auth/logout").status_code == 403
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": body["csrf_token"]}).status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_login_throttling(client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    org = make_org(db)
    user = make_user(db, (org, Role.REQUESTER))
    db.commit()
    for _ in range(settings.login_max_failures_per_email):
        r = client.post("/api/v1/auth/login", json={"email": user.email, "password": "wrong-password"})
        assert r.status_code == 401
    r = client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
    assert r.status_code == 429 and r.json()["code"] == "too_many_attempts"
    assert int(r.headers["retry-after"]) == settings.login_window_minutes * 60
    other = make_user(db, (org, Role.REQUESTER))
    db.commit()
    assert (
        client.post("/api/v1/auth/login", json={"email": other.email, "password": PASSWORD}).status_code
        == 200
    )

    monkeypatch.setattr(settings, "login_max_failures_per_ip", 1)
    r = client.post("/api/v1/auth/login", json={"email": f"nobody-{uid()}@x.test", "password": "x"})
    assert r.status_code == 429


def test_cors_and_security_headers(client: TestClient) -> None:
    allowed = client.options(
        "/api/v1/auth/me", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"}
    )
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert allowed.headers["access-control-allow-credentials"] == "true"
    evil = client.options(
        "/api/v1/auth/me", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"}
    )
    assert "access-control-allow-origin" not in evil.headers
    r = client.get("/api/v1/health/live", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
