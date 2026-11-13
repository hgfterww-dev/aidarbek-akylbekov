import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from app.api import health


def test_live(client: TestClient) -> None:
    r = client.get("/api/v1/health/live")
    assert r.status_code == 200
    assert r.headers["X-Request-ID"]


def test_ready(client: TestClient) -> None:
    assert client.get("/api/v1/health/ready").json() == {"status": "ok"}


def test_ready_without_db(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    dead = create_engine("postgresql+psycopg://x:x@127.0.0.1:1/x", connect_args={"connect_timeout": 1})
    monkeypatch.setattr(health, "engine", dead)
    r = client.get("/api/v1/health/ready")
    assert r.status_code == 503
    assert r.json() == {"code": "not_ready", "message": "Database is unavailable", "details": None}


def test_request_id_echo(client: TestClient) -> None:
    assert (
        client.get("/api/v1/health/live", headers={"X-Request-ID": "abc-123"}).headers["X-Request-ID"]
        == "abc-123"
    )


def test_unknown_route_error_shape(client: TestClient) -> None:
    r = client.get("/api/v1/nope")
    assert r.status_code == 404
    assert set(r.json()) == {"code", "message", "details"}
