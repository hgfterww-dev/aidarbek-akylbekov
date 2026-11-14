from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import InventoryItem, MaintenancePlan, Priority, Recurrence
from tests.conftest import uid
from tests.test_lifecycle import act, assign, new_request, slot, world
from tests.test_notes import upload, uploads  # noqa: F401


def test_asset_history_open_work_and_next_maintenance(client: TestClient, db: Session) -> None:
    w = world(client, db)
    item = InventoryItem(
        organization_id=w.org.id, code=f"GSK-{uid()}", name="Gasket", unit="pcs", quantity=10, unit_price=2550
    )
    plan = MaintenancePlan(
        organization_id=w.org.id,
        asset_id=w.asset,
        category_id=w.cat.id,
        title="Pump inspection",
        description="Monthly pump inspection",
        priority=Priority.NORMAL,
        first_date=date.today() + timedelta(days=10),
        recurrence=Recurrence.MONTHLY,
    )
    db.add_all([item, plan])
    db.commit()
    url = f"/api/v1/assets/{w.asset}/history"

    done = new_request(client, w)
    assign(client, w, done, w.tech1, slot(hour=9))
    act(client, w.t1, done, "accept")
    act(client, w.t1, done, "start")
    used = client.post(
        f"/api/v1/requests/{done}/materials",
        headers=w.t1,
        json={"client_command_id": f"mat-{uid()}", "item_id": str(item.id), "quantity": 2},
    )
    assert used.status_code == 201, used.text
    assert upload(client, w.t1, done, "COMPLETION", f"cmd-{uid()}").status_code == 201
    note = "Replaced the pump seal and tested pressure."
    assert act(client, w.t1, done, "complete", {"completion_note": note}).status_code == 200
    open_rid = new_request(client, w)

    r = client.get(url, headers=w.dispatcher)
    assert r.status_code == 200, r.text
    h = r.json()
    assert h["asset"]["id"] == str(w.asset)
    assert [x["id"] for x in h["open_requests"]] == [open_rid]
    assert {x["id"] for x in h["requests"]} == {done, open_rid}
    entry = h["history"][0]
    assert h["last_completed"] == entry
    assert (entry["request_id"], entry["outcome"], entry["status"]) == (done, note, "COMPLETED")
    assert entry["technician_name"]
    assert entry["materials"] == [
        {"item_code": item.code, "item_name": "Gasket", "unit": "pcs", "quantity": 2, "total": 5100}
    ]
    assert entry["materials_total"] == 5100
    assert [a["kind"] for a in entry["attachments"]] == ["COMPLETION"]
    assert h["next_maintenance"] == {
        "plan_id": str(plan.id),
        "title": "Pump inspection",
        "occurrence_date": plan.first_date.isoformat(),
    }

    tech_view = client.get(url, headers=w.t1)
    assert tech_view.status_code == 200
    assert {x["id"] for x in tech_view.json()["requests"]} == {done}, "technician sees only their own jobs"
    assert tech_view.json()["history"][0]["attachments"], "own job files stay downloadable"
    assert client.get(url, headers=w.t2).status_code == 404, "never assigned to this asset"
    assert client.get(url, headers=w.requester).status_code == 403
    assert client.get(url, headers=w.foreign).status_code == 404
    assert client.get(url).status_code == 401

    plan.is_enabled = False
    db.commit()
    assert client.get(url, headers=w.dispatcher).json()["next_maintenance"] is None
