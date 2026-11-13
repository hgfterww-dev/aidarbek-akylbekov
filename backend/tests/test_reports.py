from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import (
    Estimate,
    EstimateStatus,
    InventoryItem,
    MaterialUsage,
    ServiceRequest,
    TechnicianTimeOff,
)
from app.security import now
from tests.conftest import uid
from tests.test_lifecycle import assign, new_request, slot, world

TZ = ZoneInfo("Asia/Bishkek")


def test_dashboard_and_charts(client: TestClient, db: Session) -> None:
    w = world(client, db)
    high = new_request(client, w, priority="HIGH")
    low = new_request(client, w, priority="LOW")
    new_request(client, w, priority="NORMAL")
    window = slot(days=7, hour=10)
    assert assign(client, w, high, w.tech1, window).status_code == 200
    db.execute(
        update(ServiceRequest).where(ServiceRequest.id == low).values(status="COMPLETED", completed_at=now())
    )
    db.add(
        Estimate(
            organization_id=w.org.id,
            request_id=high,
            version=1,
            status=EstimateStatus.APPROVED,
            labor_minutes=60,
            labor_rate=120000,
            labor_total=120000,
            total=120000,
            decided_at=now(),
        )
    )
    db.add(
        Estimate(
            organization_id=w.org.id,
            request_id=high,
            version=2,
            status=EstimateStatus.SUPERSEDED,
            labor_minutes=60,
            labor_rate=999999,
            labor_total=999999,
            total=999999,
            decided_at=now(),
        )
    )
    item = InventoryItem(
        organization_id=w.org.id, code=f"I-{uid()}", name="Pipe", unit="m", quantity=5, unit_price=9000
    )
    db.add(item)
    db.flush()
    db.add(
        MaterialUsage(
            organization_id=w.org.id,
            request_id=low,
            item_id=item.id,
            quantity=2,
            unit_price_snapshot=9000,
            total=18000,
            client_command_id=f"rep-{uid()}",
        )
    )
    db.commit()

    today = datetime.now(TZ).date()
    d = client.get(f"/api/v1/reports/dashboard?from={today}&to={today}", headers=w.dispatcher).json()
    assert (
        d["by_status"]["SCHEDULED"] == 1
        and d["by_status"]["COMPLETED"] == 1
        and sum(d["by_status"].values()) == 3
    )
    assert d["open_requests"] == 2 and d["created_in_range"] == 3 and d["completed_in_range"] == 1
    assert d["approved_estimates_total"] == 120000 and "not collected revenue" in d["approved_estimates_note"]
    assert d["material_cost_total"] == 18000 and d["currency"] == "KGS"
    assert d["range"]["timezone"] == "Asia/Bishkek"

    day = datetime.fromisoformat(window[0]).astimezone(TZ).date()
    u = client.get(
        f"/api/v1/reports/dashboard?from={day}&to={day}&technician_id={w.tech1}", headers=w.dispatcher
    ).json()["utilization"]
    assert (u["planned_minutes"], u["available_minutes"], u["utilization_percent"]) == (60, 720, 8.3)
    off = datetime.combine(day, datetime.min.time(), TZ) + timedelta(hours=8)
    db.add(
        TechnicianTimeOff(
            organization_id=w.org.id, technician_id=w.tech3, start_at=off, end_at=off + timedelta(hours=2)
        )
    )
    db.commit()
    all_u = client.get(f"/api/v1/reports/dashboard?from={day}&to={day}", headers=w.dispatcher).json()[
        "utilization"
    ]
    assert all_u["available_minutes"] == 720 * 3 - 120 and all_u["planned_minutes"] == 60
    assert {t["technician_id"] for t in all_u["technicians"]} == {str(w.tech1), str(w.tech2), str(w.tech3)}

    other_cat = client.get(
        f"/api/v1/reports/dashboard?from={today}&to={today}&category_id={w.org.id}", headers=w.dispatcher
    ).json()
    assert other_cat["created_in_range"] == 0

    series = client.get("/api/v1/reports/daily", headers=w.dispatcher).json()
    assert len(series["points"]) == 14 and series["points"][-1] == {
        "date": str(today),
        "created": 3,
        "completed": 1,
    }
    assert series["unit"] == "requests per day"
    pr = client.get("/api/v1/reports/distribution?by=priority", headers=w.dispatcher).json()
    assert {s["key"]: s["count"] for s in pr["slices"]} == {"LOW": 1, "NORMAL": 1, "HIGH": 1}
    cat = client.get("/api/v1/reports/distribution?by=category", headers=w.dispatcher).json()
    assert {s["label"]: s["count"] for s in cat["slices"]} == {w.cat.name: 3}

    assert client.get("/api/v1/reports/dashboard", headers=w.requester).status_code == 403
    assert (
        client.get(
            f"/api/v1/reports/dashboard?from={today}&to={today - timedelta(days=1)}", headers=w.dispatcher
        ).status_code
        == 422
    )
    assert client.get("/api/v1/reports/daily?days=1000", headers=w.dispatcher).status_code == 422
    foreign = client.get(f"/api/v1/reports/dashboard?from={today}&to={today}", headers=w.foreign).json()
    assert foreign["created_in_range"] == 0 and foreign["material_cost_total"] == 0
