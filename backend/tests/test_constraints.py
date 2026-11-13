from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import insert, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Asset,
    Assignment,
    IdempotencyRecord,
    InventoryItem,
    MaintenancePlan,
    Organization,
    Priority,
    Recurrence,
    Role,
    ServiceCategory,
    ServiceRequest,
    TechnicianProfile,
)
from tests.conftest import make_org, make_property, make_user, uid

T0 = datetime(2030, 1, 7, 10, 0, tzinfo=UTC)


def sqlstate(exc: IntegrityError) -> str | None:
    return getattr(exc.orig, "sqlstate", None)


def make_request(db: Session, org: Organization) -> ServiceRequest:
    cat = ServiceCategory(organization_id=org.id, name=f"Cat {uid()}", default_duration_minutes=60)
    prop = make_property(db, org)
    db.add(cat)
    db.flush()
    requester = make_user(db, (org, Role.REQUESTER))
    req = ServiceRequest(
        organization_id=org.id,
        title="Leaking pipe",
        description="Water is leaking under the kitchen sink.",
        category_id=cat.id,
        property_id=prop.id,
        requester_id=requester.id,
        priority=Priority.NORMAL,
        sla_budget_minutes=24 * 60,
    )
    db.add(req)
    db.flush()
    return req


def make_tech(db: Session, org: Organization) -> TechnicianProfile:
    user = make_user(db, (org, Role.TECHNICIAN))
    tech = TechnicianProfile(organization_id=org.id, user_id=user.id)
    db.add(tech)
    db.flush()
    return tech


def assign(
    db: Session, req: ServiceRequest, tech: TechnicianProfile, start: datetime, hours: float = 1
) -> None:
    db.add(
        Assignment(
            organization_id=req.organization_id,
            request_id=req.id,
            technician_id=tech.id,
            start_at=start,
            end_at=start + timedelta(hours=hours),
        )
    )
    db.flush()


def test_exclude_rejects_overlap(db: Session) -> None:
    org = make_org(db)
    tech = make_tech(db, org)
    assign(db, make_request(db, org), tech, T0)
    db.commit()
    with pytest.raises(IntegrityError) as e:
        assign(db, make_request(db, org), tech, T0 + timedelta(minutes=30))
    assert sqlstate(e.value) == "23P01"
    db.rollback()


def test_exclude_allows_adjacent_and_inactive(db: Session) -> None:
    org = make_org(db)
    tech = make_tech(db, org)
    first = make_request(db, org)
    assign(db, first, tech, T0)
    assign(db, make_request(db, org), tech, T0 + timedelta(hours=1))
    db.execute(update(Assignment).where(Assignment.request_id == first.id).values(active=False))
    assign(db, make_request(db, org), tech, T0)
    db.commit()


def test_assignment_min_duration(db: Session) -> None:
    org = make_org(db)
    with pytest.raises(IntegrityError) as e:
        assign(db, make_request(db, org), make_tech(db, org), T0, hours=0.25)
    assert sqlstate(e.value) == "23514"
    db.rollback()


def test_inventory_never_negative(db: Session) -> None:
    org = make_org(db)
    item = InventoryItem(
        organization_id=org.id, code="PIPE", name="Pipe", unit="pcs", quantity=2, unit_price=15000
    )
    db.add(item)
    db.commit()
    guarded = update(InventoryItem).where(InventoryItem.id == item.id, InventoryItem.quantity >= 3)
    assert (
        db.execute(guarded.values(quantity=InventoryItem.quantity - 3).returning(InventoryItem.id)).first()
        is None
    )
    with pytest.raises(IntegrityError) as e:
        db.execute(update(InventoryItem).where(InventoryItem.id == item.id).values(quantity=-1))
    assert sqlstate(e.value) == "23514"
    db.rollback()


def test_idempotency_key_unique_per_org(db: Session) -> None:
    a, b = make_org(db), make_org(db)
    row = {
        "client_command_id": "cmd-1",
        "command": "note",
        "payload_hash": "h",
        "status_code": 201,
        "response": {},
    }
    db.execute(
        insert(IdempotencyRecord), [{**row, "organization_id": a.id}, {**row, "organization_id": b.id}]
    )
    db.commit()
    with pytest.raises(IntegrityError) as e:
        db.execute(insert(IdempotencyRecord).values(**row, organization_id=a.id))
    assert sqlstate(e.value) == "23505"
    db.rollback()


def test_maintenance_occurrence_on_conflict_do_nothing(db: Session) -> None:
    org = make_org(db)
    req = make_request(db, org)
    asset = Asset(organization_id=org.id, property_id=req.property_id, code="BOILER-1", name="Boiler")
    db.add(asset)
    db.flush()
    plan = MaintenancePlan(
        organization_id=org.id,
        asset_id=asset.id,
        category_id=req.category_id,
        title="Boiler check",
        description="Monthly boiler inspection",
        priority=Priority.LOW,
        first_date=date(2030, 1, 1),
        recurrence=Recurrence.MONTHLY,
    )
    db.add(plan)
    db.commit()
    sql = text(
        "INSERT INTO service_requests (organization_id, title, description, category_id, property_id, "
        "requester_id, priority, sla_budget_minutes, maintenance_plan_id, occurrence_date) "
        "VALUES (:o, 'PM: boiler', 'Generated preventive maintenance request', "
        ":c, :p, :r, 'LOW', 2880, :pl, :d) "
        "ON CONFLICT (maintenance_plan_id, occurrence_date) DO NOTHING RETURNING id"
    )
    params = {
        "o": org.id,
        "c": req.category_id,
        "p": req.property_id,
        "r": req.requester_id,
        "pl": plan.id,
        "d": date(2030, 1, 1),
    }
    assert db.execute(sql, params).first() is not None
    assert db.execute(sql, params).first() is None
    db.rollback()


def test_cross_tenant_reference_rejected(db: Session) -> None:
    a, b = make_org(db), make_org(db)
    req = make_request(db, a)
    foreign_tech = make_tech(db, b)
    db.commit()
    with pytest.raises(IntegrityError) as e:
        assign(db, req, foreign_tech, T0 + timedelta(days=30))
    assert sqlstate(e.value) == "23503"
    db.rollback()
