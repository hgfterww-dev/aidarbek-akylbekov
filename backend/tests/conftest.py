import os
import uuid
from collections.abc import Iterator

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL")
if not TEST_DB:
    raise pytest.UsageError(
        "TEST_DATABASE_URL is not set (e.g. postgresql+psycopg://fixflow:fixflow@127.0.0.1:5432/fixflow_test)"
    )
os.environ["DATABASE_URL"] = TEST_DB

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Organization, OrganizationMembership, Property, PropertyAccess, Role, User  # noqa: E402
from app.security import hash_password  # noqa: E402

PASSWORD = "correct-horse-battery"
PASSWORD_HASH = hash_password(PASSWORD)


@pytest.fixture(scope="session", autouse=True)
def migrated() -> None:
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", TEST_DB or "")
    command.upgrade(cfg, "head")


@pytest.fixture
def db() -> Iterator[Session]:
    with SessionLocal() as s:
        yield s


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


def uid() -> str:
    return uuid.uuid4().hex[:10]


def make_org(db: Session) -> Organization:
    org = Organization(name=f"Org {uid()}", slug=f"org-{uid()}")
    db.add(org)
    db.flush()
    return org


def make_user(db: Session, *memberships: tuple[Organization, Role], active: bool = True) -> User:
    user = User(
        email=f"u{uid()}@example.test", full_name="Test User", password_hash=PASSWORD_HASH, is_active=active
    )
    db.add(user)
    db.flush()
    for org, role in memberships:
        db.add(OrganizationMembership(organization_id=org.id, user_id=user.id, role=role))
    db.flush()
    return user


def make_property(db: Session, org: Organization) -> Property:
    p = Property(organization_id=org.id, name="HQ", address="Bishkek, Chui 1")
    db.add(p)
    db.flush()
    return p


def grant(db: Session, user: User, *props: Property) -> None:
    """Lets a requester file requests for the given properties (ASSET-03)."""
    for p in props:
        db.add(PropertyAccess(organization_id=p.organization_id, property_id=p.id, user_id=user.id))
    db.flush()


def login(client: TestClient, user: User) -> dict[str, str]:
    r = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": PASSWORD, "client": "mobile"}
    )
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}
