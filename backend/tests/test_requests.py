import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import (
    Asset,
    AssetStatus,
    Assignment,
    Organization,
    Role,
    ServiceCategory,
    ServiceRequest,
    TechnicianProfile,
)
from app.security import now
from tests.conftest import grant, login, make_org, make_property, make_user, uid


@dataclass
class World:
    org: Organization
    cat: ServiceCategory
    prop_id: Any
    asset_id: Any
    other_prop_id: Any
    requester: dict[str, str]
    requester2: dict[str, str]
    dispatcher: dict[str, str]
    tech: dict[str, str]
    tech_id: Any
    foreign: dict[str, str]


def world(client: TestClient, db: Session) -> World:
    org, other = make_org(db), make_org(db)
    cat = ServiceCategory(organization_id=org.id, name=f"Plumbing {uid()}", default_duration_minutes=60)
    db.add(cat)
    prop, prop2 = make_property(db, org), make_property(db, org)
    db.flush()
    asset = Asset(organization_id=org.id, property_id=prop.id, code=f"A-{uid()}", name="Pump")
    db.add(asset)
    users = [
        make_user(db, (org, r)) for r in (Role.REQUESTER, Role.REQUESTER, Role.DISPATCHER, Role.TECHNICIAN)
    ]
    foreign = make_user(db, (other, Role.ADMIN))
    grant(db, users[0], prop, prop2)
    grant(db, users[1], prop, prop2)
    tech = TechnicianProfile(organization_id=org.id, user_id=users[3].id)
    db.add(tech)
    db.commit()
    h = [login(client, u) for u in (*users, foreign)]
    return World(org, cat, prop.id, asset.id, prop2.id, h[0], h[1], h[2], h[3], tech.id, h[4])


def payload(w: World, **kw: Any) -> dict[str, Any]:
    body = {
        "title": "Leaking pipe in kitchen",
        "description": "Water is dripping from the pipe under the sink.",
        "category_id": str(w.cat.id),
        "property_id": str(w.prop_id),
        "asset_id": str(w.asset_id),
        "priority": "HIGH",
    }
    return {**body, **kw}


def create(client: TestClient, w: World, headers: dict[str, str] | None = None, **kw: Any) -> dict[str, Any]:
    r = client.post("/api/v1/requests", json=payload(w, **kw), headers=headers or w.requester)
    assert r.status_code == 201, r.text
    return r.json()


def test_create_request(client: TestClient, db: Session) -> None:
    w = world(client, db)
    r = create(client, w)
    assert r["status"] == "SUBMITTED"
    assert r["sla"]["budget_minutes"] == 480 and r["sla"]["due_at"]
    assert r["asset"]["id"] == str(w.asset_id) and r["currency"] == "KGS"
    assert r["number"] > 0


def test_create_validation(client: TestClient, db: Session) -> None:
    w = world(client, db)

    def post(**kw: Any) -> Any:
        return client.post("/api/v1/requests", json=payload(w, **kw), headers=w.requester)

    assert post(title="abc").status_code == 422
    assert post(description="too short").status_code == 422
    assert post(description="x" * 3001).status_code == 422
    assert post(priority="URGENT").status_code == 422
    r = post(
        asset_id=None, preferred_start_at="2030-01-01T10:00:00Z", preferred_end_at="2030-01-01T09:00:00Z"
    )
    assert r.status_code == 422
    r = post(asset_id=None, preferred_start_at="2030-01-01T10:00:00Z")
    assert r.status_code == 422
    r = post(property_id=str(w.other_prop_id))
    assert r.status_code == 422 and r.json()["details"] == {"field": "asset_id"}

    db.execute(update(Asset).where(Asset.id == w.asset_id).values(status=AssetStatus.RETIRED))
    db.execute(update(ServiceCategory).where(ServiceCategory.id == w.cat.id).values(is_enabled=False))
    db.commit()
    assert post().json()["code"] == "category_disabled"


def test_foreign_ids_rejected(client: TestClient, db: Session) -> None:
    w, w2 = world(client, db), world(client, db)
    r = client.post("/api/v1/requests", json=payload(w, category_id=str(w2.cat.id)), headers=w.requester)
    assert r.status_code == 422 and r.json()["details"] == {"field": "category_id"}
    r = client.post(
        "/api/v1/requests", json=payload(w, property_id=str(w2.prop_id), asset_id=None), headers=w.requester
    )
    assert r.status_code == 422
    r = client.post("/api/v1/requests", json=payload(w, asset_id=str(w2.asset_id)), headers=w.requester)
    assert r.status_code == 422
    assert client.post("/api/v1/requests", json=payload(w), headers=w.tech).status_code == 403


def test_visibility(client: TestClient, db: Session) -> None:
    w = world(client, db)
    mine = create(client, w)
    theirs = create(client, w, headers=w.requester2)
    assert client.get(f"/api/v1/requests/{theirs['id']}", headers=w.requester).status_code == 404
    assert {i["id"] for i in client.get("/api/v1/requests", headers=w.requester).json()["items"]} == {
        mine["id"]
    }
    assert client.get("/api/v1/requests", headers=w.dispatcher).json()["total"] == 2
    assert client.get(f"/api/v1/requests/{mine['id']}", headers=w.foreign).status_code == 404
    assert client.get("/api/v1/requests", headers=w.foreign).json()["total"] == 0

    assert client.get("/api/v1/requests", headers=w.tech).json()["total"] == 0
    start = now() + timedelta(days=1)
    db.add(
        Assignment(
            organization_id=w.org.id,
            request_id=mine["id"],
            technician_id=w.tech_id,
            start_at=start,
            end_at=start + timedelta(hours=1),
        )
    )
    db.commit()
    items = client.get("/api/v1/requests", headers=w.tech).json()["items"]
    assert [i["id"] for i in items] == [mine["id"]]
    assert items[0]["technician"]["id"] == str(w.tech_id)
    assert client.get(f"/api/v1/requests/{theirs['id']}", headers=w.tech).status_code == 404
    flt = client.get(f"/api/v1/requests?technician_id={w.tech_id}", headers=w.dispatcher).json()
    assert [i["id"] for i in flt["items"]] == [mine["id"]]


def test_filters_sort_search_pagination(client: TestClient, db: Session) -> None:
    w = world(client, db)
    low = create(client, w, priority="LOW", title="Broken window latch", asset_id=None)
    high = create(client, w, priority="HIGH")
    normal = create(client, w, priority="NORMAL")
    db.execute(
        update(ServiceRequest)
        .where(ServiceRequest.id == high["id"])
        .values(sla_due_at=now() - timedelta(hours=1), sla_at_risk_at=now() - timedelta(hours=3))
    )
    db.commit()
    get = lambda qs: client.get(f"/api/v1/requests?{qs}", headers=w.dispatcher).json()  # noqa: E731

    assert [i["id"] for i in get("priority=LOW")["items"]] == [low["id"]]
    assert {i["id"] for i in get("priority=LOW&priority=NORMAL")["items"]} == {low["id"], normal["id"]}
    overdue = get("sla_state=OVERDUE")
    assert [i["id"] for i in overdue["items"]] == [high["id"]] and overdue["items"][0]["sla"][
        "state"
    ] == "OVERDUE"
    assert [i["id"] for i in get("sort=priority")["items"]][0] == high["id"]
    assert [i["id"] for i in get("sort=oldest")["items"]] == [low["id"], high["id"], normal["id"]]
    assert [i["id"] for i in get("sort=due")["items"]][0] == high["id"]
    assert [i["id"] for i in get("q=window")["items"]] == [low["id"]]
    assert [i["id"] for i in get(f"q=%23{normal['number']}")["items"]] == [normal["id"]]
    assert get("q=Chui")["total"] == 3
    assert get("q=100%25")["total"] == 0
    page = get("page_size=2&page=2&sort=oldest")
    assert page["total"] == 3 and [i["id"] for i in page["items"]] == [normal["id"]]
    assert get("status=SUBMITTED")["total"] == 3 and get("status=CLOSED")["total"] == 0
    assert client.get("/api/v1/requests?status=NOPE", headers=w.dispatcher).status_code == 422


def test_requester_property_access(client: TestClient, db: Session) -> None:
    w = world(client, db)
    newcomer = make_user(db, (w.org, Role.REQUESTER))
    db.commit()
    h = login(client, newcomer)

    r = client.post("/api/v1/requests", json=payload(w), headers=h)
    assert r.status_code == 422 and r.json()["code"] == "property_not_allowed"
    assert r.json()["details"] == {"field": "property_id"}
    assert client.get("/api/v1/properties", headers=h).json()["total"] == 0
    assert client.get(f"/api/v1/properties/{w.prop_id}", headers=h).status_code == 404
    assert client.get("/api/v1/assets", headers=h).json()["total"] == 0
    assert client.get(f"/api/v1/assets/{w.asset_id}", headers=h).status_code == 404
    assert client.get(f"/api/v1/properties/{w.prop_id}/requesters", headers=h).status_code == 403

    url = f"/api/v1/properties/{w.prop_id}/requesters"
    listed = client.get(url, headers=w.dispatcher).json()
    assert {x["user_id"]: x["granted"] for x in listed}[str(newcomer.id)] is False
    bad = client.put(url, json={"user_ids": [str(newcomer.id), str(uuid.uuid4())]}, headers=w.dispatcher)
    assert bad.status_code == 422 and bad.json()["details"]["field"] == "user_ids"
    granted_ids = [x["user_id"] for x in listed if x["granted"]] + [str(newcomer.id)]
    r = client.put(url, json={"user_ids": granted_ids}, headers=w.dispatcher)
    assert r.status_code == 200
    assert {x["user_id"] for x in r.json() if x["granted"]} == set(granted_ids)

    assert [p["id"] for p in client.get("/api/v1/properties", headers=h).json()["items"]] == [str(w.prop_id)]
    assert client.post("/api/v1/requests", json=payload(w), headers=h).status_code == 201
    assert client.put(url, json={"user_ids": []}, headers=w.foreign).status_code == 404

    client.put(
        url, json={"user_ids": [i for i in granted_ids if i != str(newcomer.id)]}, headers=w.dispatcher
    )
    assert client.post("/api/v1/requests", json=payload(w), headers=h).status_code == 422
    assert client.get("/api/v1/requests", headers=h).json()["total"] == 1, "existing requests stay visible"
