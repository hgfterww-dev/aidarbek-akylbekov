"""Deterministic, idempotent demo seed. All accounts and data are DISPOSABLE demo fixtures.

Run: python -m app.seed
"""

import hashlib
import struct
import uuid
import zlib
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import settings
from app.db import SessionLocal
from app.models import (
    Asset,
    AssetServiceHistory,
    AssetStatus,
    Assignment,
    AssignmentStatus,
    AuditEvent,
    BusinessHours,
    Estimate,
    EstimateLine,
    EstimateStatus,
    EvidenceFile,
    Feedback,
    FileKind,
    InventoryItem,
    InventoryMovement,
    MaintenancePlan,
    MaterialUsage,
    NoteVisibility,
    Notification,
    Organization,
    OrganizationMembership,
    Priority,
    Property,
    PropertyAccess,
    Recurrence,
    RequestStatus,
    Role,
    ServiceCategory,
    ServiceRequest,
    TechnicianAvailability,
    TechnicianProfile,
    TechnicianSkill,
    TechnicianTimeOff,
    User,
    WorkNote,
)
from app.security import hash_password
from app.sla import BUDGET_MINUTES, DEFAULT_HOURS, Calendar, business_time_between, schedule

PASSWORD = "FixFlow-demo-2026"
NS = uuid.UUID("6f1c3c39-3b7e-4e55-9d0c-2f4b1d7f0a11")
TZ = ZoneInfo("Asia/Bishkek")
CAL = Calendar(TZ, DEFAULT_HOURS, frozenset())
S = RequestStatus
ACTIVE = {S.SCHEDULED, S.ACCEPTED, S.IN_PROGRESS, S.BLOCKED}
DONE = {S.COMPLETED, S.CLOSED, S.REOPENED}


def sid(key: str) -> uuid.UUID:
    return uuid.uuid5(NS, key)


def labor_total(minutes: int, rate_per_hour: int) -> int:
    return (minutes * rate_per_hour + 30) // 60


def png(rgb: tuple[int, int, int], size: int = 16) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    raw = b"".join(b"\x00" + bytes(rgb) * size for _ in range(size))
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    )


class Seeder:
    def __init__(self, db: Session, now: datetime) -> None:
        self.db = db
        self.now = now
        self.today = now.astimezone(TZ).date()
        self.password_hash = hash_password(PASSWORD)
        self.inserted = 0
        self.slots: dict[tuple[uuid.UUID, bool], int] = {}

    def put(self, model: Any, key: str, **values: Any) -> uuid.UUID:
        id_ = sid(key)
        res = self.db.execute(
            insert(model)
            .values(id=id_, **values)
            .on_conflict_do_nothing(index_elements=["id"])
            .returning(model.id)
        )
        self.inserted += res.first() is not None
        return id_

    def at(self, day: date, hour: int, minute: int = 0) -> datetime:
        return datetime.combine(day, time(hour, minute), TZ).astimezone(UTC)

    def business_day(self, offset: int) -> date:
        d = self.today
        while d.weekday() >= 5:
            d += timedelta(days=1)
        for _ in range(offset):
            d += timedelta(days=1)
            while d.weekday() >= 5:
                d += timedelta(days=1)
        return d

    def slot(self, tech: uuid.UUID, status: RequestStatus) -> tuple[datetime, datetime]:
        today = status in (S.IN_PROGRESS, S.BLOCKED)
        key = (tech, today)
        k = self.slots.get(key, 0)
        self.slots[key] = k + 1
        if today:
            start = self.at(self.business_day(0), 8 + k)
            return start, start + timedelta(hours=1)
        start = self.at(self.business_day(1 + k // 4), 9 + 2 * (k % 4))
        return start, start + timedelta(hours=2)

    def run(self) -> None:
        orgs = [
            self.org("bfs", "Bishkek Facility Services", "bishkek-fs"),
            self.org("osh", "Osh TechCare", "osh-techcare"),
        ]
        bfs, osh = orgs
        users = {
            "admin.bfs": ("Aida Admin", [(bfs, Role.ADMIN)]),
            "dispatcher.bfs": ("Daniyar Dispatcher", [(bfs, Role.DISPATCHER)]),
            "admin.osh": ("Ormon Admin", [(osh, Role.ADMIN)]),
            "dual": ("Dana Dual (both orgs)", [(bfs, Role.DISPATCHER), (osh, Role.REQUESTER)]),
            "req1.bfs": ("Rustam Requester", [(bfs, Role.REQUESTER)]),
            "req2.bfs": ("Saltanat Requester", [(bfs, Role.REQUESTER)]),
            "req3.bfs": ("Timur Requester", [(bfs, Role.REQUESTER)]),
            "req4.osh": ("Gulnara Requester", [(osh, Role.REQUESTER)]),
            "req5.osh": ("Bakyt Requester", [(osh, Role.REQUESTER)]),
            "tech1.bfs": ("Azamat Plumber", [(bfs, Role.TECHNICIAN)]),
            "tech2.bfs": ("Elnura Electrician", [(bfs, Role.TECHNICIAN)]),
            "tech3.bfs": ("Kanat HVAC", [(bfs, Role.TECHNICIAN)]),
            "tech4.bfs": ("Meerim Elevators", [(bfs, Role.TECHNICIAN)]),
            "tech5.osh": ("Nurlan Plumber-HVAC", [(osh, Role.TECHNICIAN)]),
            "tech6.osh": ("Aibek Electrician", [(osh, Role.TECHNICIAN)]),
        }
        uid = {k: self.user(k, name, ms) for k, (name, ms) in users.items()}
        cats = {
            bfs: self.categories(
                bfs,
                "bfs",
                [
                    ("Plumbing", ["plumbing"], 90),
                    ("Electrical", ["electrical"], 60),
                    ("HVAC", ["hvac"], 120),
                    ("Elevator", ["elevator"], 120),
                    ("General repair", ["general"], 60),
                ],
            ),
            osh: self.categories(
                osh,
                "osh",
                [
                    ("Plumbing", ["plumbing"], 90),
                    ("Electrical", ["electrical"], 60),
                    ("HVAC", ["hvac"], 120),
                ],
            ),
        }
        techs = {
            bfs: [
                self.tech(bfs, uid["tech1.bfs"], "t1", ["plumbing", "general"], range(5)),
                self.tech(bfs, uid["tech2.bfs"], "t2", ["electrical", "general"], range(5)),
                self.tech(bfs, uid["tech3.bfs"], "t3", ["hvac", "electrical"], range(5)),
                self.tech(bfs, uid["tech4.bfs"], "t4", ["elevator", "general"], range(6)),
            ],
            osh: [
                self.tech(osh, uid["tech5.osh"], "t5", ["plumbing", "hvac"], range(5)),
                self.tech(osh, uid["tech6.osh"], "t6", ["electrical", "general"], range(5)),
            ],
        }
        off = self.business_day(6)
        self.put(
            TechnicianTimeOff,
            "timeoff:t2",
            organization_id=bfs,
            technician_id=techs[bfs][1],
            start_at=self.at(off, 0),
            end_at=self.at(off + timedelta(days=1), 0),
            reason="Vacation day",
        )
        props = {
            bfs: self.properties(
                bfs,
                "bfs",
                [
                    ("Ala-Too Business Center", "Bishkek, Chui Ave 120"),
                    ("Vefa Residence", "Bishkek, Gorkogo 1/2"),
                    ("Asia Mall Service Block", "Bishkek, Chui Ave 155"),
                    ("School No. 61", "Bishkek, Toktonalieva 4"),
                    ("Dordoi Plaza Offices", "Bishkek, Ibraimova 115"),
                    ("Green Park Apartments", "Bishkek, Isanova 79"),
                ],
            ),
            osh: self.properties(
                osh,
                "osh",
                [
                    ("Osh Central Clinic", "Osh, Lenina 220"),
                    ("Kelechek Market Hall", "Osh, Kurmanjan Datka 9"),
                    ("Sulaiman Hotel", "Osh, Masalieva 33"),
                    ("Osh State Library", "Osh, Navoi 18"),
                ],
            ),
        }
        assets = {
            bfs: self.assets(
                bfs,
                "BFS",
                props[bfs],
                cats[bfs],
                [
                    (0, 2, "Rooftop chiller", "Chiller"),
                    (0, 3, "Passenger elevator A", "Elevator"),
                    (1, 0, "Boiler room pump", "Pump"),
                    (1, 1, "Main switchboard", "Switchboard"),
                    (2, 2, "AHU-3 air handler", "Air handler"),
                    (3, 0, "Water heater", "Water heater"),
                    (4, 3, "Freight elevator", "Elevator"),
                    (5, 1, "Backup generator", "Generator"),
                    (5, 0, "Old boiler (retired)", "Boiler"),
                ],
            ),
            osh: self.assets(
                osh,
                "OSH",
                props[osh],
                cats[osh],
                [
                    (0, 2, "Operating room AC", "Split AC"),
                    (0, 1, "Clinic UPS", "UPS"),
                    (1, 0, "Market water main", "Pipeline"),
                    (2, 2, "Hotel rooftop VRF", "VRF"),
                    (2, 0, "Hotel boiler", "Boiler"),
                    (3, 1, "Library lighting panel", "Panel"),
                ],
            ),
        }
        items = {
            bfs: self.inventory(
                bfs,
                "BFS",
                [
                    ("PIPE-20", "PPR pipe 20 mm", "m", 120, 20, 9000),
                    ("VALVE-15", 'Ball valve 1/2"', "pcs", 25, 5, 45000),
                    ("SEAL-KIT", "Gasket seal kit", "kit", 3, 5, 38000),
                    ("CABLE-25", "Copper cable 2.5 mm2", "m", 300, 50, 6500),
                    ("BREAKER-16", "Circuit breaker 16A", "pcs", 18, 4, 52000),
                    ("FILTER-G4", "AHU filter G4", "pcs", 12, 4, 110000),
                    ("FREON-410", "Refrigerant R410A", "kg", 9, 3, 180000),
                    ("BELT-A42", "V-belt A42", "pcs", 6, 2, 64000),
                    ("ROPE-LUB", "Elevator rope lubricant", "l", 4, 1, 95000),
                    ("LAMP-LED", "LED tube 18W", "pcs", 60, 10, 22000),
                    ("SEALANT", "Silicone sealant", "pcs", 14, 4, 30000),
                    ("FUSE-10", "Fuse 10A", "pcs", 40, 10, 3500),
                ],
            ),
            osh: self.inventory(
                osh,
                "OSH",
                [
                    ("PIPE-25", "PPR pipe 25 mm", "m", 80, 20, 11000),
                    ("VALVE-20", 'Ball valve 3/4"', "pcs", 2, 4, 56000),
                    ("CABLE-15", "Copper cable 1.5 mm2", "m", 200, 50, 4800),
                    ("BREAKER-25", "Circuit breaker 25A", "pcs", 10, 3, 58000),
                    ("FILTER-AC", "Split AC filter", "pcs", 16, 4, 35000),
                    ("FREON-32", "Refrigerant R32", "kg", 6, 2, 165000),
                    ("BATT-12V", "UPS battery 12V 9Ah", "pcs", 8, 2, 240000),
                    ("LAMP-E27", "LED bulb E27", "pcs", 50, 10, 9000),
                ],
            ),
        }
        self.plans(bfs, osh, assets, cats, uid["admin.bfs"], uid["admin.osh"])
        self.requests(
            bfs,
            "bfs",
            cats[bfs],
            props[bfs],
            assets[bfs],
            techs[bfs],
            items[bfs],
            [uid["req1.bfs"], uid["req2.bfs"], uid["req3.bfs"]],
            [uid["dispatcher.bfs"], uid["admin.bfs"], uid["dual"]],
            PLAN_BFS,
        )
        self.requests(
            osh,
            "osh",
            cats[osh],
            props[osh],
            assets[osh],
            techs[osh],
            items[osh],
            [uid["req4.osh"], uid["req5.osh"], uid["dual"]],
            [uid["admin.osh"]],
            PLAN_OSH,
        )
        self.access(bfs, props[bfs], [uid["req1.bfs"], uid["req2.bfs"], uid["req3.bfs"]])
        self.access(osh, props[osh], [uid["req4.osh"], uid["req5.osh"], uid["dual"]])

    def access(self, org: uuid.UUID, props: list[uuid.UUID], requesters: list[uuid.UUID]) -> None:
        """Requesters may use every property of their organization except the last one (to demo ASSET-03),
        plus the properties of their own seeded requests."""
        used = self.db.execute(
            select(ServiceRequest.requester_id, ServiceRequest.property_id).where(
                ServiceRequest.organization_id == org, ServiceRequest.requester_id.in_(requesters)
            )
        ).all()
        pairs = {(u, p) for u in requesters for p in props[:-1]} | {(u, p) for u, p in used}
        for user, prop in sorted(pairs):
            res = self.db.execute(
                insert(PropertyAccess)
                .values(id=sid(f"access:{user}:{prop}"), organization_id=org, property_id=prop, user_id=user)
                .on_conflict_do_nothing()
                .returning(PropertyAccess.id)
            )
            self.inserted += res.first() is not None

    def org(self, key: str, name: str, slug: str) -> uuid.UUID:
        org = self.put(Organization, f"org:{key}", name=name, slug=slug, timezone="Asia/Bishkek")
        for wd in range(5):
            self.put(
                BusinessHours,
                f"hours:{key}:{wd}",
                organization_id=org,
                weekday=wd,
                opens_at=time(9),
                closes_at=time(18),
            )
        return org

    def user(self, key: str, name: str, memberships: list[tuple[uuid.UUID, Role]]) -> uuid.UUID:
        user = self.put(
            User,
            f"user:{key}",
            email=f"{key}@demo.fixflow.test",
            full_name=name,
            password_hash=self.password_hash,
        )
        for org, role in memberships:
            self.put(
                OrganizationMembership, f"member:{key}:{org}", organization_id=org, user_id=user, role=role
            )
        return user

    def categories(self, org: uuid.UUID, key: str, rows: list[tuple[str, list[str], int]]) -> list[uuid.UUID]:
        return [
            self.put(
                ServiceCategory,
                f"cat:{key}:{name}",
                organization_id=org,
                name=name,
                description=f"{name} maintenance and repair",
                required_skills=skills,
                default_duration_minutes=minutes,
            )
            for name, skills, minutes in rows
        ]

    def tech(self, org: uuid.UUID, user: uuid.UUID, key: str, skills: list[str], days: range) -> uuid.UUID:
        tech = self.put(TechnicianProfile, f"tech:{key}", organization_id=org, user_id=user)
        for s in skills:
            self.put(TechnicianSkill, f"skill:{key}:{s}", organization_id=org, technician_id=tech, skill=s)
        for wd in days:
            self.put(
                TechnicianAvailability,
                f"avail:{key}:{wd}",
                organization_id=org,
                technician_id=tech,
                weekday=wd,
                start_time=time(8),
                end_time=time(19),
            )
        return tech

    def properties(self, org: uuid.UUID, key: str, rows: list[tuple[str, str]]) -> list[uuid.UUID]:
        return [
            self.put(
                Property,
                f"prop:{key}:{i}",
                organization_id=org,
                name=name,
                address=addr,
                contact_instructions="Call the building manager on arrival.",
            )
            for i, (name, addr) in enumerate(rows)
        ]

    def assets(
        self,
        org: uuid.UUID,
        prefix: str,
        props: list[uuid.UUID],
        cats: list[uuid.UUID],
        rows: list[tuple[int, int, str, str]],
    ) -> list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]:
        out = []
        for i, (p, c, name, kind) in enumerate(rows):
            status = AssetStatus.RETIRED if "retired" in name else AssetStatus.ACTIVE
            a = self.put(
                Asset,
                f"asset:{prefix}:{i}",
                organization_id=org,
                property_id=props[p],
                category_id=cats[c],
                code=f"{prefix}-{i + 1:03d}",
                name=name,
                asset_type=kind,
                serial_number=f"SN-{prefix}-{1000 + i}",
                installed_on=date(2018 + i % 6, 1 + i % 12, 10),
                status=status,
            )
            if status == AssetStatus.ACTIVE:
                out.append((a, props[p], cats[c]))
        return out

    def inventory(
        self, org: uuid.UUID, prefix: str, rows: list[tuple[str, str, str, int, int, int]]
    ) -> list[tuple[uuid.UUID, int]]:
        out = []
        for code, name, unit, qty, threshold, price in rows:
            item = self.put(
                InventoryItem,
                f"item:{prefix}:{code}",
                organization_id=org,
                code=code,
                name=name,
                unit=unit,
                quantity=qty,
                reorder_threshold=threshold,
                unit_price=price,
            )
            self.put(
                InventoryMovement,
                f"move:{prefix}:{code}",
                organization_id=org,
                item_id=item,
                delta=qty,
                reason="Initial stock (seed)",
            )
            out.append((item, price))
        return out

    def plans(
        self,
        bfs: uuid.UUID,
        osh: uuid.UUID,
        assets: dict[uuid.UUID, list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]]],
        cats: dict[uuid.UUID, list[uuid.UUID]],
        admin_bfs: uuid.UUID,
        admin_osh: uuid.UUID,
    ) -> None:
        rows = [
            (
                bfs,
                "chiller",
                assets[bfs][0],
                "Monthly chiller inspection",
                Recurrence.MONTHLY,
                -14,
                admin_bfs,
            ),
            (
                bfs,
                "elevator",
                assets[bfs][1],
                "Weekly elevator safety check",
                Recurrence.WEEKLY,
                3,
                admin_bfs,
            ),
            (
                osh,
                "or-ac",
                assets[osh][0],
                "Operating room AC filter change",
                Recurrence.MONTHLY,
                10,
                admin_osh,
            ),
        ]
        for org, key, (asset, _prop, cat), title, rec, offset, by in rows:
            self.put(
                MaintenancePlan,
                f"plan:{key}",
                organization_id=org,
                asset_id=asset,
                category_id=cat,
                title=title,
                description=f"{title} according to the manufacturer checklist.",
                priority=Priority.NORMAL,
                first_date=self.today + timedelta(days=offset),
                recurrence=rec,
                created_by=by,
            )

    def requests(
        self,
        org: uuid.UUID,
        key: str,
        cats: list[uuid.UUID],
        props: list[uuid.UUID],
        assets: list[tuple[uuid.UUID, uuid.UUID, uuid.UUID]],
        techs: list[uuid.UUID],
        items: list[tuple[uuid.UUID, int]],
        requesters: list[uuid.UUID],
        staff: list[uuid.UUID],
        plan: list[RequestStatus],
    ) -> None:
        prios = [Priority.LOW, Priority.NORMAL, Priority.HIGH]
        first_active: tuple[uuid.UUID, datetime, datetime] | None = None
        for i, status in enumerate(plan):
            rk = f"req:{key}:{i}"
            prio = prios[i % 3]
            if i % 2 == 0 and assets:
                asset, prop, cat = assets[i // 2 % len(assets)]
            else:
                asset, prop, cat = None, props[i % len(props)], cats[i % len(cats)]
            ci = cats.index(cat)
            tech = techs[ci % len(techs)]
            terminal = status in DONE or status == S.CANCELED
            created = self.now - (
                timedelta(days=3 + i % 12, hours=i % 7) if terminal else timedelta(hours=1 + 2 * (i % 5))
            )
            title, desc = TEXTS[ci % len(TEXTS)]
            values: dict[str, Any] = {
                "organization_id": org,
                "title": f"{title} #{i + 1}",
                "description": desc,
                "category_id": cat,
                "property_id": prop,
                "asset_id": asset,
                "requester_id": requesters[i % len(requesters)],
                "priority": prio,
                "status": status,
                "created_at": created,
                "updated_at": created,
                "sla_budget_minutes": BUDGET_MINUTES[prio],
            }
            if i == 1:
                values.update(
                    title="Overdue: no heating in the east wing",
                    priority=Priority.HIGH,
                    sla_budget_minutes=BUDGET_MINUTES[Priority.HIGH],
                    status=S.TRIAGED,
                    created_at=self.now - timedelta(days=6),
                    escalated_at=self.now - timedelta(days=4),
                )
            if status in DONE:
                values["completed_at"] = created + timedelta(days=2)
            if status == S.REOPENED:
                values["completed_at"] = None
            if status in (S.CLOSED, S.CANCELED):
                values["closed_at"] = created + timedelta(days=3)
            r = ServiceRequest(sla_budget_minutes=values["sla_budget_minutes"], sla_consumed_minutes=0)
            schedule(CAL, r, values["created_at"])
            values.update(sla_due_at=r.sla_due_at, sla_at_risk_at=r.sla_at_risk_at)

            estimate = ESTIMATES.get((key, i))
            if estimate == EstimateStatus.AWAITING_APPROVAL:
                consumed = business_time_between(CAL, values["created_at"], self.now)
                values.update(
                    sla_paused_at=self.now,
                    sla_due_at=None,
                    sla_at_risk_at=None,
                    sla_consumed_minutes=int(consumed.total_seconds() // 60),
                )
            if i == len(plan) - 1 and status == S.TRIAGED and first_active:
                _, s, e = first_active
                values.update(
                    title="Collision candidate: same slot as an existing job",
                    preferred_start_at=s,
                    preferred_end_at=e,
                )
            req = self.put(ServiceRequest, rk, **values)
            self.put(
                AuditEvent,
                f"audit:{rk}:created",
                organization_id=org,
                actor_id=values["requester_id"],
                action="request.created",
                entity_type="service_request",
                entity_id=str(req),
                after={"status": "SUBMITTED", "priority": values["priority"].value},
                created_at=values["created_at"],
            )
            if values["status"] != S.SUBMITTED:
                self.put(
                    AuditEvent,
                    f"audit:{rk}:status",
                    organization_id=org,
                    actor_id=staff[0],
                    action="request.status_changed",
                    entity_type="service_request",
                    entity_id=str(req),
                    before={"status": "SUBMITTED"},
                    after={"status": values["status"].value},
                    created_at=values["created_at"] + timedelta(minutes=30),
                )

            if status in ACTIVE:
                start, end = self.slot(tech, status)
                first_active = first_active or (tech, start, end)
                astatus = {
                    S.SCHEDULED: AssignmentStatus.SCHEDULED,
                    S.ACCEPTED: AssignmentStatus.ACCEPTED,
                }.get(status, AssignmentStatus.IN_PROGRESS)
                self.put(
                    Assignment,
                    f"assign:{rk}",
                    organization_id=org,
                    request_id=req,
                    technician_id=tech,
                    start_at=start,
                    end_at=end,
                    status=astatus,
                    assigned_by=staff[0],
                )
                self.put(
                    Notification,
                    f"notif:{rk}:assigned",
                    organization_id=org,
                    recipient_id=self.tech_user(tech),
                    kind="assignment.created",
                    title=f"New assignment: {values['title']}",
                    request_id=req,
                )
            elif status in DONE:
                start = values["created_at"] + timedelta(days=1)
                self.put(
                    Assignment,
                    f"assign:{rk}",
                    organization_id=org,
                    request_id=req,
                    technician_id=tech,
                    start_at=start,
                    end_at=start + timedelta(hours=2),
                    status=AssignmentStatus.COMPLETED,
                    active=False,
                    assigned_by=staff[0],
                )
                self.completion(org, rk, req, tech, asset, values, items, i)
            if status == S.TRIAGED and i % 4 == 0:
                start = values["created_at"] + timedelta(hours=1)
                self.put(
                    Assignment,
                    f"assign:{rk}:declined",
                    organization_id=org,
                    request_id=req,
                    technician_id=tech,
                    start_at=start,
                    end_at=start + timedelta(hours=1),
                    status=AssignmentStatus.DECLINED,
                    active=False,
                    ended_reason="Declined: no access to the site that day",
                    assigned_by=staff[0],
                )
            if status == S.BLOCKED:
                self.put(
                    WorkNote,
                    f"note:{rk}:blocked",
                    organization_id=org,
                    request_id=req,
                    author_id=self.tech_user(tech),
                    visibility=NoteVisibility.INTERNAL,
                    body="Blocked: waiting for the tenant to provide access to the technical room.",
                )
            if i % 5 == 0 and status != S.CANCELED:
                self.evidence(
                    org, f"{rk}:intake", req, FileKind.INTAKE, values["requester_id"], (200, 80, 60)
                )
            if estimate:
                self.estimate(
                    org, rk, req, estimate, items, staff[0], values["requester_id"], values["created_at"]
                )
            if i == 1:
                for s in staff:
                    self.put(
                        Notification,
                        f"notif:{rk}:overdue:{s}",
                        organization_id=org,
                        recipient_id=s,
                        kind="sla.overdue",
                        title=f"SLA overdue: {values['title']}",
                        request_id=req,
                        dedupe_key=f"sla-overdue:{req}",
                    )

    def tech_user(self, tech: uuid.UUID) -> uuid.UUID:
        return self.db.get_one(TechnicianProfile, tech).user_id

    def completion(
        self,
        org: uuid.UUID,
        rk: str,
        req: uuid.UUID,
        tech: uuid.UUID,
        asset: uuid.UUID | None,
        values: dict[str, Any],
        items: list[tuple[uuid.UUID, int]],
        i: int,
    ) -> None:
        done_at = values["created_at"] + timedelta(days=2)
        tech_user = self.tech_user(tech)
        self.put(
            WorkNote,
            f"note:{rk}:done",
            organization_id=org,
            request_id=req,
            author_id=tech_user,
            visibility=NoteVisibility.PUBLIC,
            body="Work completed, system tested and handed over to the tenant.",
            client_command_id=f"seed-note-{rk}",
            created_at=done_at,
        )
        self.evidence(org, f"{rk}:completion", req, FileKind.COMPLETION, tech_user, (40, 160, 90))
        item, price = items[i % len(items)]
        qty = 1 + i % 3
        self.put(
            MaterialUsage,
            f"usage:{rk}",
            organization_id=org,
            request_id=req,
            item_id=item,
            technician_id=tech,
            quantity=qty,
            unit_price_snapshot=price,
            total=qty * price,
            client_command_id=f"seed-usage-{rk}",
            created_by=tech_user,
            created_at=done_at,
        )
        if asset:
            self.put(
                AssetServiceHistory,
                f"history:{rk}",
                organization_id=org,
                asset_id=asset,
                request_id=req,
                technician_id=tech,
                serviced_at=done_at,
                outcome="Repaired and verified",
            )
        if values["status"] == S.CLOSED:
            self.put(
                Feedback,
                f"feedback:{rk}",
                organization_id=org,
                request_id=req,
                requester_id=values["requester_id"],
                rating=4 + i % 2,
                comment="Quick and tidy work, thank you.",
            )

    def evidence(
        self,
        org: uuid.UUID,
        key: str,
        req: uuid.UUID,
        kind: FileKind,
        by: uuid.UUID,
        rgb: tuple[int, int, int],
    ) -> None:
        data = png(rgb)
        fid = sid(f"file:{key}")
        storage_key = f"{org}/{fid}.png"
        path = Path(settings.upload_dir) / storage_key
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(data)
        self.put(
            EvidenceFile,
            f"file:{key}",
            organization_id=org,
            request_id=req,
            kind=kind,
            storage_key=storage_key,
            original_name=f"{kind.value.lower()}.png",
            content_type="image/png",
            size_bytes=len(data),
            width=16,
            height=16,
            sha256=hashlib.sha256(data).hexdigest(),
            uploaded_by=by,
        )

    def estimate(
        self,
        org: uuid.UUID,
        rk: str,
        req: uuid.UUID,
        status: EstimateStatus,
        items: list[tuple[uuid.UUID, int]],
        author: uuid.UUID,
        requester: uuid.UUID,
        created: datetime,
    ) -> None:
        versions = (
            [EstimateStatus.SUPERSEDED, EstimateStatus.APPROVED]
            if status == EstimateStatus.SUPERSEDED
            else [status]
        )
        prev = None
        for v, st in enumerate(versions, start=1):
            minutes, rate = 90 + 30 * v, 120000
            lines = [(items[v % len(items)], 2), (items[(v + 3) % len(items)], 1)]
            mat = sum(price * q for (_, price), q in lines)
            labor = labor_total(minutes, rate)
            submitted = None if st == EstimateStatus.DRAFT else created + timedelta(hours=v)
            decided = st in (EstimateStatus.APPROVED, EstimateStatus.REJECTED, EstimateStatus.SUPERSEDED)
            rejected = st in (EstimateStatus.REJECTED, EstimateStatus.SUPERSEDED)
            est = self.put(
                Estimate,
                f"est:{rk}:{v}",
                organization_id=org,
                request_id=req,
                version=v,
                previous_id=prev,
                status=st,
                labor_minutes=minutes,
                labor_rate=rate,
                labor_total=labor,
                materials_total=mat,
                total=labor + mat,
                created_by=author,
                submitted_at=submitted,
                decided_at=submitted + timedelta(hours=2) if decided and submitted else None,
                decided_by=requester if decided else None,
                rejection_reason="Too expensive, please revise materials" if rejected else None,
            )
            for n, ((item, price), q) in enumerate(lines):
                self.put(
                    EstimateLine,
                    f"line:{rk}:{v}:{n}",
                    organization_id=org,
                    estimate_id=est,
                    inventory_item_id=item,
                    description=f"Material line {n + 1}",
                    quantity=q,
                    unit_price=price,
                    line_total=q * price,
                    position=n,
                )
            prev = est


TEXTS = [
    (
        "Leaking pipe in the basement",
        "Water is leaking from the pipe joint near the boiler room, floor is wet.",
    ),
    ("Power outage on the 3rd floor", "Several offices on the third floor have no power since this morning."),
    (
        "Air conditioning not cooling",
        "The AC unit runs but the air is warm; the room temperature is above 28 C.",
    ),
    ("Elevator stops between floors", "The passenger elevator occasionally stops between floors 4 and 5."),
    ("Broken door closer at the entrance", "The main entrance door slams shut; the closer arm is detached."),
]
PLAN_BFS = (
    [S.SUBMITTED] * 5
    + [S.TRIAGED] * 5
    + [S.SCHEDULED] * 4
    + [S.ACCEPTED] * 3
    + [S.IN_PROGRESS] * 4
    + [S.BLOCKED] * 2
    + [S.COMPLETED] * 4
    + [S.REOPENED] * 2
    + [S.CLOSED] * 5
    + [S.CANCELED] * 2
    + [S.TRIAGED]
)
PLAN_OSH = (
    [S.SUBMITTED] * 2
    + [S.TRIAGED] * 2
    + [S.SCHEDULED] * 2
    + [S.ACCEPTED] * 1
    + [S.IN_PROGRESS] * 2
    + [S.BLOCKED] * 1
    + [S.COMPLETED] * 2
    + [S.REOPENED] * 1
    + [S.CLOSED] * 2
    + [S.CANCELED] * 1
)
ESTIMATES = {
    ("bfs", 10): EstimateStatus.DRAFT,
    ("bfs", 14): EstimateStatus.AWAITING_APPROVAL,
    ("bfs", 17): EstimateStatus.APPROVED,
    ("bfs", 6): EstimateStatus.REJECTED,
    ("bfs", 18): EstimateStatus.SUPERSEDED,
    ("osh", 6): EstimateStatus.APPROVED,
}


def seed(db: Session, now: datetime | None = None) -> int:
    s = Seeder(db, now or datetime.now(UTC).replace(second=0, microsecond=0))
    s.run()
    db.commit()
    return s.inserted


def main() -> None:
    with SessionLocal() as db:
        n = seed(db)
    print(f"Seed complete: {n} new rows. Demo password for all accounts: {PASSWORD}")
    print(
        "Accounts: admin.bfs, dispatcher.bfs, admin.osh, dual, req1..3.bfs, req4..5.osh, "
        "tech1..4.bfs, tech5..6.osh"
    )
    print("Email format: <account>@demo.fixflow.test (disposable demo credentials)")


if __name__ == "__main__":
    main()
