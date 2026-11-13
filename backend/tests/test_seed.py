from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    Asset,
    Assignment,
    Estimate,
    EvidenceFile,
    Feedback,
    InventoryItem,
    MaintenancePlan,
    Organization,
    OrganizationMembership,
    Priority,
    Property,
    RequestStatus,
    Role,
    ServiceCategory,
    ServiceRequest,
    TechnicianProfile,
)
from app.security import now
from app.seed import PASSWORD, seed


def count(db: Session, model: Any, orgs: list[Any]) -> int:
    return db.scalar(select(func.count()).select_from(model).where(model.organization_id.in_(orgs))) or 0


def test_seed_is_complete_and_idempotent(
    db: Session, client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    assert seed(db) > 0
    assert seed(db) == 0

    orgs = list(
        db.scalars(select(Organization.id).where(Organization.slug.in_(["bishkek-fs", "osh-techcare"])))
    )
    assert len(orgs) == 2
    roles = Counter(
        db.scalars(
            select(OrganizationMembership.role).where(OrganizationMembership.organization_id.in_(orgs))
        )
    )
    assert roles[Role.REQUESTER] >= 5 and roles[Role.DISPATCHER] + roles[Role.ADMIN] >= 3
    assert count(db, TechnicianProfile, orgs) >= 6
    assert count(db, Property, orgs) >= 10 and count(db, Asset, orgs) >= 15
    assert count(db, ServiceCategory, orgs) >= 8 and count(db, InventoryItem, orgs) >= 20
    assert count(db, MaintenancePlan, orgs) >= 3

    reqs = list(db.scalars(select(ServiceRequest).where(ServiceRequest.organization_id.in_(orgs))))
    assert len(reqs) >= 50
    assert {r.status for r in reqs} == set(RequestStatus)
    assert {r.priority for r in reqs} == set(Priority)
    assert any(r.sla_due_at and r.sla_due_at < now() and r.status == RequestStatus.TRIAGED for r in reqs)
    assert any(r.preferred_start_at for r in reqs)
    active = {
        RequestStatus.SCHEDULED,
        RequestStatus.ACCEPTED,
        RequestStatus.IN_PROGRESS,
        RequestStatus.BLOCKED,
    }
    assert count(db, Assignment, orgs) > 0
    active_assignments = db.scalar(
        select(func.count())
        .select_from(Assignment)
        .where(Assignment.organization_id.in_(orgs), Assignment.active)
    )
    assert active_assignments == sum(r.status in active for r in reqs)
    assert set(db.scalars(select(Estimate.status).where(Estimate.organization_id.in_(orgs)))) >= {
        "DRAFT",
        "AWAITING_APPROVAL",
        "APPROVED",
        "REJECTED",
        "SUPERSEDED",
    }
    assert count(db, Feedback, orgs) > 0
    files = list(db.scalars(select(EvidenceFile.storage_key).where(EvidenceFile.organization_id.in_(orgs))))
    assert files and all((tmp_path / k).is_file() for k in files)
    low = select(InventoryItem.id).where(
        InventoryItem.organization_id.in_(orgs), InventoryItem.quantity <= InventoryItem.reorder_threshold
    )
    assert db.scalars(low).first() is not None

    r = client.post("/api/v1/auth/login", json={"email": "dual@demo.fixflow.test", "password": PASSWORD})
    assert r.status_code == 200
    assert {m["role"] for m in r.json()["memberships"]} == {"DISPATCHER", "REQUESTER"}
    assert r.json()["current_organization_id"] is None
