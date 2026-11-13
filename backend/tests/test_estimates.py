from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import InventoryItem, Notification, Role, ServiceRequest
from tests.conftest import login, make_user, uid
from tests.test_lifecycle import W, act, assign, new_request, slot, world


def item(db: Session, w: W, price: int = 45000, qty: int = 10) -> str:
    i = InventoryItem(
        organization_id=w.org.id,
        code=f"V-{uid()}",
        name="Ball valve",
        unit="pcs",
        quantity=qty,
        unit_price=price,
    )
    db.add(i)
    db.commit()
    return str(i.id)


def body(item_id: str, minutes: int = 90) -> dict[str, Any]:
    return {
        "labor_minutes": minutes,
        "labor_rate": 120000,
        "lines": [
            {"inventory_item_id": item_id, "quantity": 2},
            {"description": "Disposal fee", "quantity": 1, "unit_price": 15000},
        ],
    }


def accepted(client: TestClient, w: W, hour: int) -> str:
    rid = new_request(client, w)
    assert assign(client, w, rid, w.tech1, slot(hour=hour)).status_code == 200
    assert act(client, w.t1, rid, "accept").status_code == 200
    return rid


def post(client: TestClient, h: dict[str, str], url: str, json: Any = None, key: str | None = None) -> Any:
    return client.post(f"/api/v1{url}", json=json, headers={**h, **({"Idempotency-Key": key} if key else {})})


def test_estimate_reject_revise_approve(client: TestClient, db: Session) -> None:
    w = world(client, db)
    iid = item(db, w)
    rid = accepted(client, w, 10)

    r = post(client, w.dispatcher, f"/requests/{rid}/estimates", body(iid))
    assert r.status_code == 201
    v1 = r.json()
    assert (
        v1["status"],
        v1["version"],
        v1["labor_total"],
        v1["materials_total"],
        v1["total"],
        v1["currency"],
    ) == ("DRAFT", 1, 180000, 105000, 285000, "KGS")
    assert [line["line_total"] for line in v1["lines"]] == [90000, 15000]
    assert (
        post(client, w.dispatcher, f"/requests/{rid}/estimates", body(iid)).json()["code"] == "draft_exists"
    )
    assert client.get(f"/api/v1/requests/{rid}/estimates", headers=w.requester).json() == []
    assert client.get(f"/api/v1/estimates/{v1['id']}", headers=w.requester).status_code == 404
    r = client.put(f"/api/v1/estimates/{v1['id']}", json=body(iid, minutes=60), headers=w.dispatcher)
    assert r.json()["total"] == 120000 + 105000

    assert act(client, w.t1, rid, "start").status_code == 200  # draft does not gate work
    act(client, w.t1, rid, "block", {"reason": "Need approval"})
    act(client, w.t1, rid, "unblock", {"reason": "Continue"})

    rid = accepted(client, w, 12)
    v1 = post(client, w.dispatcher, f"/requests/{rid}/estimates", body(iid)).json()
    before = client.get(f"/api/v1/requests/{rid}", headers=w.dispatcher).json()["sla"]
    r = post(client, w.dispatcher, f"/estimates/{v1['id']}/submit")
    assert r.json()["status"] == "AWAITING_APPROVAL" and r.json()["submitted_at"]
    sla = client.get(f"/api/v1/requests/{rid}", headers=w.dispatcher).json()["sla"]
    assert sla["paused"] and sla["due_at"] is None and before["due_at"]
    assert (
        client.put(f"/api/v1/estimates/{v1['id']}", json=body(iid), headers=w.dispatcher).status_code == 409
    )
    assert db.scalars(
        select(Notification).where(Notification.request_id == rid, Notification.kind == "estimate.submitted")
    ).first()
    r = act(client, w.t1, rid, "start")
    assert r.status_code == 409 and r.json()["code"] == "estimate_not_approved"

    assert post(client, w.t1, f"/estimates/{v1['id']}/approve", {"version": 1}).status_code == 403
    assert post(client, w.requester, f"/estimates/{v1['id']}/reject", {"version": 1}).status_code == 422
    r = post(client, w.requester, f"/estimates/{v1['id']}/approve", {"version": 2})
    assert r.status_code == 409 and r.json()["code"] == "estimate_version_mismatch"
    r = post(client, w.requester, f"/estimates/{v1['id']}/reject", {"version": 1, "reason": "Too expensive"})
    assert r.json()["status"] == "REJECTED" and r.json()["decided_by_name"]
    assert not client.get(f"/api/v1/requests/{rid}", headers=w.dispatcher).json()["sla"]["paused"]
    assert act(client, w.t1, rid, "start").status_code == 409

    v2 = post(client, w.dispatcher, f"/requests/{rid}/estimates", body(iid, minutes=30)).json()
    assert v2["version"] == 2 and v2["previous_id"] == v1["id"]
    post(client, w.dispatcher, f"/estimates/{v2['id']}/submit")
    assert (
        post(client, w.requester, f"/estimates/{v2['id']}/approve", {"version": 2}).json()["status"]
        == "APPROVED"
    )
    assert act(client, w.t1, rid, "start").json()["status"] == "IN_PROGRESS"

    versions = client.get(f"/api/v1/requests/{rid}/estimates", headers=w.requester).json()
    assert [(v["version"], v["status"]) for v in versions] == [(1, "SUPERSEDED"), (2, "APPROVED")]
    assert versions[0]["rejection_reason"] == "Too expensive"
    detail = client.get(f"/api/v1/requests/{rid}", headers=w.requester).json()
    assert detail["estimate_status"] == "APPROVED" and detail["estimate_total"] == versions[1]["total"]


def test_sla_pause_keeps_consumed_budget(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    req = db.get_one(ServiceRequest, rid)
    est = post(client, w.dispatcher, f"/requests/{rid}/estimates", body(item(db, w))).json()
    post(client, w.dispatcher, f"/estimates/{est['id']}/submit")
    db.refresh(req)
    assert req.sla_paused_at is not None and 0 <= req.sla_consumed_minutes <= req.sla_budget_minutes
    consumed = req.sla_consumed_minutes
    post(client, w.requester, f"/estimates/{est['id']}/approve", {"version": 1})
    db.refresh(req)
    assert req.sla_paused_at is None and req.sla_due_at is not None and req.sla_consumed_minutes == consumed


def test_concurrent_decisions_and_isolation(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = new_request(client, w)
    est = post(client, w.dispatcher, f"/requests/{rid}/estimates", body(item(db, w))).json()
    post(client, w.dispatcher, f"/estimates/{est['id']}/submit")

    def go(action: str) -> int:
        payload = {"version": 1, **({"reason": "No thanks"} if action == "reject" else {})}
        with TestClient(app) as c:
            return post(c, w.requester, f"/estimates/{est['id']}/{action}", payload).status_code

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(go, ["approve", "reject"])) == [200, 409]

    assert client.get(f"/api/v1/estimates/{est['id']}", headers=w.foreign).status_code == 404
    assert post(client, w.foreign, f"/requests/{rid}/estimates", body(item(db, w, 1))).status_code == 404
    another = login(client, make_requester(db, w))
    assert client.get(f"/api/v1/estimates/{est['id']}", headers=another).status_code == 404


def make_requester(db: Session, w: W) -> Any:
    u = make_user(db, (w.org, Role.REQUESTER))
    db.commit()
    return u


def test_withdraw_rejected_unblocks_start_and_idempotent_decision(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = accepted(client, w, 15)
    est = post(client, w.dispatcher, f"/requests/{rid}/estimates", body(item(db, w))).json()
    post(client, w.dispatcher, f"/estimates/{est['id']}/submit")
    first = post(
        client,
        w.requester,
        f"/estimates/{est['id']}/reject",
        {"version": 1, "reason": "Later"},
        key="dec-1234",
    )
    again = post(
        client,
        w.requester,
        f"/estimates/{est['id']}/reject",
        {"version": 1, "reason": "Later"},
        key="dec-1234",
    )
    assert (
        again.status_code == 200
        and again.headers["Idempotent-Replay"] == "true"
        and again.json() == first.json()
    )
    assert act(client, w.t1, rid, "start").status_code == 409
    assert post(client, w.dispatcher, f"/estimates/{est['id']}/withdraw").json()["status"] == "SUPERSEDED"
    assert act(client, w.t1, rid, "start").json()["status"] == "IN_PROGRESS"
    assert (
        post(
            client,
            w.dispatcher,
            f"/requests/{rid}/estimates",
            {"labor_minutes": 1, "labor_rate": 1, "lines": [{"quantity": 1}]},
        ).status_code
        == 422
    )
