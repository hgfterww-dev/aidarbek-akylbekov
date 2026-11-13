from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import OrganizationMembership, Role
from tests.conftest import login, make_org, make_property, make_user


def test_foreign_resource_is_404(client: TestClient, db: Session) -> None:
    a, b = make_org(db), make_org(db)
    own, foreign = make_property(db, a), make_property(db, b)
    user = make_user(db, (a, Role.ADMIN))
    db.commit()
    h = login(client, user)
    assert client.get(f"/api/v1/properties/{own.id}", headers=h).status_code == 200
    r = client.get(f"/api/v1/properties/{foreign.id}", headers=h)
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"


def test_role_in_other_org_grants_nothing(client: TestClient, db: Session) -> None:
    a, b = make_org(db), make_org(db)
    make_user(db, (b, Role.ADMIN))
    user = make_user(db, (a, Role.REQUESTER))
    db.commit()
    h = login(client, user)
    assert client.get("/api/v1/staff", headers=h).status_code == 403


def test_staff_list_scoped_to_org(client: TestClient, db: Session) -> None:
    a, b = make_org(db), make_org(db)
    admin = make_user(db, (a, Role.ADMIN))
    outsider = make_user(db, (b, Role.ADMIN))
    db.commit()
    emails = {s["email"] for s in client.get("/api/v1/staff", headers=login(client, admin)).json()}
    assert admin.email in emails and outsider.email not in emails


def test_deactivated_membership_loses_access(client: TestClient, db: Session) -> None:
    org = make_org(db)
    user = make_user(db, (org, Role.ADMIN))
    db.commit()
    h = login(client, user)
    db.execute(
        update(OrganizationMembership)
        .where(OrganizationMembership.user_id == user.id)
        .values(is_active=False)
    )
    db.commit()
    r = client.get("/api/v1/organizations/current", headers=h)
    assert r.status_code == 403
    assert r.json()["code"] == "not_a_member"
