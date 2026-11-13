from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.main import app
from app.models import InventoryItem, InventoryMovement, MaterialUsage
from tests.conftest import uid
from tests.test_lifecycle import W, act, assign, new_request, slot, world


def in_progress(client: TestClient, w: W, hour: int, tech: Any = None, headers: Any = None) -> str:
    rid = new_request(client, w)
    assert assign(client, w, rid, tech or w.tech1, slot(hour=hour)).status_code == 200
    assert act(client, w.t1 if headers is None else headers, rid, "accept").status_code == 200
    assert act(client, w.t1 if headers is None else headers, rid, "start").status_code == 200
    return rid


def stock(db: Session, w: W, qty: int, price: int = 50000) -> str:
    i = InventoryItem(
        organization_id=w.org.id,
        code=f"I-{uid()}",
        name="Seal kit",
        unit="kit",
        quantity=qty,
        unit_price=price,
    )
    db.add(i)
    db.commit()
    return str(i.id)


def use(client: TestClient, h: dict[str, str], rid: str, item: str, qty: int, cmd: str) -> Any:
    return client.post(
        f"/api/v1/requests/{rid}/materials",
        headers=h,
        json={"client_command_id": cmd, "item_id": item, "quantity": qty},
    )


def qty(db: Session, item: str) -> int:
    db.expire_all()
    return db.get_one(InventoryItem, item).quantity


def test_consume_replay_and_insufficient(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = in_progress(client, w, 10)
    item = stock(db, w, 3)
    r = use(client, w.t1, rid, item, 2, "cmd-usage-0001")
    assert r.status_code == 201
    assert (r.json()["remaining_stock"], r.json()["unit_price_snapshot"], r.json()["total"]) == (
        1,
        50000,
        100000,
    )
    again = use(client, w.t1, rid, item, 2, "cmd-usage-0001")
    assert (
        again.status_code == 201 and again.headers["Idempotent-Replay"] == "true" and again.json() == r.json()
    )
    assert qty(db, item) == 1
    assert use(client, w.t1, rid, item, 1, "cmd-usage-0001").json()["code"] == "idempotency_conflict"

    r = use(client, w.t1, rid, item, 2, "cmd-usage-0002")
    assert r.status_code == 409 and r.json()["code"] == "insufficient_stock"
    assert r.json()["details"] == {"available": 1, "requested": 2}
    assert qty(db, item) == 1
    assert (
        db.scalar(select(func.count()).select_from(MaterialUsage).where(MaterialUsage.request_id == rid)) == 1
    )
    assert (
        db.scalar(
            select(func.count()).select_from(InventoryMovement).where(InventoryMovement.item_id == item)
        )
        == 1
    )

    db.execute(update(InventoryItem).where(InventoryItem.id == item).values(unit_price=99999))
    db.commit()
    listed = client.get(f"/api/v1/requests/{rid}/materials", headers=w.requester).json()
    assert [(u["quantity"], u["unit_price_snapshot"]) for u in listed] == [(2, 50000)]


def test_concurrent_last_unit(client: TestClient, db: Session) -> None:
    w = world(client, db)
    a = in_progress(client, w, 9)
    b = in_progress(client, w, 11)
    item = stock(db, w, 1)

    def go(args: tuple[str, str]) -> int:
        with TestClient(app) as c:
            return use(c, w.t1, args[0], item, 1, args[1]).status_code

    with ThreadPoolExecutor(2) as pool:
        codes = sorted(pool.map(go, [(a, "race-cmd-a"), (b, "race-cmd-b")]))
    assert codes == [201, 409]
    assert qty(db, item) == 0
    assert (
        db.scalar(select(func.count()).select_from(MaterialUsage).where(MaterialUsage.item_id == item)) == 1
    )


def test_usage_permissions(client: TestClient, db: Session) -> None:
    w = world(client, db)
    rid = in_progress(client, w, 13)
    item = stock(db, w, 5)
    assert use(client, w.requester, rid, item, 1, "perm-cmd-01").status_code == 403
    assert use(client, w.dispatcher, rid, item, 1, "perm-cmd-02").status_code == 403
    assert use(client, w.t3, rid, item, 1, "perm-cmd-03").status_code == 404
    assert use(client, w.foreign, rid, item, 1, "perm-cmd-04").status_code == 404
    assert use(client, w.t1, rid, item, 0, "perm-cmd-05").status_code == 422
    assert use(client, w.t1, rid, item, 1, "short").status_code == 422
    other = world(client, db)
    r = use(client, w.t1, rid, stock(db, other, 5), 1, "perm-cmd-06")
    assert r.status_code == 422 and r.json()["details"] == {"field": "item_id"}
    act(client, w.t1, rid, "block", {"reason": "Waiting for parts"})
    assert use(client, w.t1, rid, item, 1, "perm-cmd-07").json()["code"] == "invalid_state"
    assert qty(db, item) == 5
