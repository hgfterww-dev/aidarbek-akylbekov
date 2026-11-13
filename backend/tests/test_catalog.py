from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AuditEvent, InventoryMovement, Role
from tests.conftest import login, make_org, make_user, uid


def setup(client: TestClient, db: Session) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    org, other = make_org(db), make_org(db)
    admin = make_user(db, (org, Role.ADMIN))
    requester = make_user(db, (org, Role.REQUESTER))
    foreign = make_user(db, (other, Role.ADMIN))
    db.commit()
    return login(client, admin), login(client, requester), login(client, foreign)


def test_property_asset_crud_and_isolation(client: TestClient, db: Session) -> None:
    admin, requester, foreign = setup(client, db)
    assert (
        client.post(
            "/api/v1/properties", json={"name": "X", "address": "Somewhere 1"}, headers=requester
        ).status_code
        == 403
    )
    prop = client.post(
        "/api/v1/properties", json={"name": "HQ", "address": "Bishkek, Chui 1"}, headers=admin
    ).json()
    cat = client.post(
        "/api/v1/categories",
        json={"name": f"Plumbing {uid()}", "required_skills": ["plumbing"]},
        headers=admin,
    ).json()
    body = {"property_id": prop["id"], "category_id": cat["id"], "code": "PUMP-1", "name": "Pump"}
    r = client.post("/api/v1/assets", json=body, headers=admin)
    assert r.status_code == 201
    asset = r.json()
    dup = client.post("/api/v1/assets", json=body, headers=admin)
    assert dup.status_code == 409 and dup.json()["code"] == "duplicate"

    assert client.get(f"/api/v1/assets/{asset['id']}", headers=foreign).status_code == 404
    assert client.get(f"/api/v1/properties/{prop['id']}", headers=foreign).status_code == 404
    r = client.post("/api/v1/assets", json={**body, "code": "PUMP-2"}, headers=foreign)
    assert r.status_code == 422 and r.json()["details"] == {"field": "property_id"}
    assert client.get("/api/v1/assets", headers=foreign).json()["total"] == 0

    r = client.patch(f"/api/v1/assets/{asset['id']}", json={"status": "RETIRED"}, headers=admin)
    assert r.json()["status"] == "RETIRED"
    assert (
        client.patch(f"/api/v1/assets/{asset['id']}", json={"status": "ACTIVE"}, headers=admin).status_code
        == 409
    )


def test_category_disable_hidden_from_requester(client: TestClient, db: Session) -> None:
    admin, requester, _ = setup(client, db)
    cat = client.post("/api/v1/categories", json={"name": f"HVAC {uid()}"}, headers=admin).json()
    client.patch(f"/api/v1/categories/{cat['id']}", json={"is_enabled": False}, headers=admin)
    ids = {c["id"] for c in client.get("/api/v1/categories", headers=requester).json()}
    assert cat["id"] not in ids
    ids = {c["id"] for c in client.get("/api/v1/categories?include_disabled=true", headers=admin).json()}
    assert cat["id"] in ids


def test_inventory_stock_addition_and_low_stock(client: TestClient, db: Session) -> None:
    admin, requester, foreign = setup(client, db)
    item = client.post(
        "/api/v1/inventory",
        json={"code": "VALVE", "name": "Valve", "unit": "pcs", "reorder_threshold": 5, "unit_price": 45000},
        headers=admin,
    ).json()
    assert item["quantity"] == 0 and item["low_stock"]
    low = client.get("/api/v1/inventory?low_stock=true", headers=admin).json()
    assert [i["id"] for i in low["items"]] == [item["id"]]

    r = client.post(
        f"/api/v1/inventory/{item['id']}/stock-additions",
        json={"quantity": 10, "reason": "Delivery"},
        headers=admin,
    )
    assert r.status_code == 200 and r.json()["quantity"] == 10 and not r.json()["low_stock"]
    moves = db.scalar(
        select(func.count()).select_from(InventoryMovement).where(InventoryMovement.item_id == item["id"])
    )
    assert moves == 1
    assert (
        db.scalar(
            select(AuditEvent).where(
                AuditEvent.action == "inventory.stock_added", AuditEvent.entity_id == item["id"]
            )
        )
        is not None
    )

    bad = client.post(
        f"/api/v1/inventory/{item['id']}/stock-additions", json={"quantity": 0, "reason": "x"}, headers=admin
    )
    assert bad.status_code == 422
    assert client.get("/api/v1/inventory", headers=requester).status_code == 403
    assert client.get(f"/api/v1/inventory/{item['id']}", headers=foreign).status_code == 404
    assert (
        client.post(
            f"/api/v1/inventory/{item['id']}/stock-additions",
            json={"quantity": 1, "reason": "steal"},
            headers=foreign,
        ).status_code
        == 404
    )


def test_page_size_is_capped(client: TestClient, db: Session) -> None:
    admin, _, _ = setup(client, db)
    assert client.get("/api/v1/properties?page_size=1000", headers=admin).status_code == 422
