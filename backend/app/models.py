import uuid
from datetime import date, datetime, time
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Index,
    Integer,
    MetaData,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, ExcludeConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

NAMING = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_N_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class Role(StrEnum):
    REQUESTER = "REQUESTER"
    DISPATCHER = "DISPATCHER"
    ADMIN = "ADMIN"
    TECHNICIAN = "TECHNICIAN"


class Priority(StrEnum):
    LOW = "LOW"
    NORMAL = "NORMAL"
    HIGH = "HIGH"


class RequestStatus(StrEnum):
    SUBMITTED = "SUBMITTED"
    TRIAGED = "TRIAGED"
    SCHEDULED = "SCHEDULED"
    ACCEPTED = "ACCEPTED"
    IN_PROGRESS = "IN_PROGRESS"
    BLOCKED = "BLOCKED"
    COMPLETED = "COMPLETED"
    REOPENED = "REOPENED"
    CLOSED = "CLOSED"
    CANCELED = "CANCELED"


class AssignmentStatus(StrEnum):
    SCHEDULED = "SCHEDULED"
    ACCEPTED = "ACCEPTED"
    IN_PROGRESS = "IN_PROGRESS"
    DECLINED = "DECLINED"
    UNASSIGNED = "UNASSIGNED"
    COMPLETED = "COMPLETED"
    CANCELED = "CANCELED"


class AssetStatus(StrEnum):
    ACTIVE = "ACTIVE"
    OUT_OF_SERVICE = "OUT_OF_SERVICE"
    RETIRED = "RETIRED"


class EstimateStatus(StrEnum):
    DRAFT = "DRAFT"
    AWAITING_APPROVAL = "AWAITING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SUPERSEDED = "SUPERSEDED"


class Recurrence(StrEnum):
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"


class NoteVisibility(StrEnum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"


class FileKind(StrEnum):
    INTAKE = "INTAKE"
    COMPLETION = "COMPLETION"
    NOTE = "NOTE"


def enum(cls: type[StrEnum]) -> Enum:
    return Enum(cls, native_enum=False, create_constraint=True, length=32, name=cls.__name__.lower())


def tenant_fk(cols: list[str], target: str, **kw: Any) -> ForeignKeyConstraint:
    return ForeignKeyConstraint(
        ["organization_id", *cols], [f"{target}.organization_id", f"{target}.id"], **kw
    )


def org_id_unique() -> UniqueConstraint:
    return UniqueConstraint("organization_id", "id")


class IdMixin:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, server_default=text("gen_random_uuid()"))


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class TenantMixin(IdMixin, TimestampMixin):
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"), index=True)


class Organization(IdMixin, TimestampMixin, Base):
    __tablename__ = "organizations"
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(64), unique=True)
    timezone: Mapped[str] = mapped_column(String(64), server_default="Asia/Bishkek")
    currency: Mapped[str] = mapped_column(String(3), server_default="KGS")
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (CheckConstraint("currency = 'KGS'", name="currency_kgs"),)


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"
    email: Mapped[str] = mapped_column(String(254))
    full_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (Index("uq_users_email_lower", func.lower(text("email")), unique=True),)


class OrganizationMembership(TenantMixin, Base):
    __tablename__ = "organization_memberships"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    role: Mapped[Role] = mapped_column(enum(Role))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (UniqueConstraint("organization_id", "user_id"), org_id_unique())


class UserSession(IdMixin, Base):
    __tablename__ = "user_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    organization_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizations.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BusinessHours(TenantMixin, Base):
    __tablename__ = "business_hours"
    weekday: Mapped[int] = mapped_column(SmallInteger)
    opens_at: Mapped[time] = mapped_column(Time)
    closes_at: Mapped[time] = mapped_column(Time)
    __table_args__ = (
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("closes_at > opens_at", name="interval_order"),
    )


class Holiday(TenantMixin, Base):
    __tablename__ = "holidays"
    day: Mapped[date] = mapped_column(Date)
    name: Mapped[str] = mapped_column(String(200))
    __table_args__ = (UniqueConstraint("organization_id", "day"),)


class ServiceCategory(TenantMixin, Base):
    __tablename__ = "service_categories"
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text, server_default="")
    required_skills: Mapped[list[str]] = mapped_column(ARRAY(String(64)), server_default="{}")
    default_duration_minutes: Mapped[int] = mapped_column(Integer)
    is_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (
        UniqueConstraint("organization_id", "name"),
        org_id_unique(),
        CheckConstraint("default_duration_minutes >= 30", name="duration_min"),
    )


class TechnicianProfile(TenantMixin, Base):
    __tablename__ = "technician_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (UniqueConstraint("organization_id", "user_id"), org_id_unique())


class TechnicianSkill(TenantMixin, Base):
    __tablename__ = "technician_skills"
    technician_id: Mapped[uuid.UUID] = mapped_column()
    skill: Mapped[str] = mapped_column(String(64))
    __table_args__ = (
        tenant_fk(["technician_id"], "technician_profiles"),
        UniqueConstraint("technician_id", "skill"),
    )


class TechnicianAvailability(TenantMixin, Base):
    __tablename__ = "technician_availability"
    technician_id: Mapped[uuid.UUID] = mapped_column(index=True)
    weekday: Mapped[int] = mapped_column(SmallInteger)
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    __table_args__ = (
        tenant_fk(["technician_id"], "technician_profiles"),
        CheckConstraint("weekday BETWEEN 0 AND 6", name="weekday_range"),
        CheckConstraint("end_time > start_time", name="interval_order"),
    )


class TechnicianTimeOff(TenantMixin, Base):
    __tablename__ = "technician_time_off"
    technician_id: Mapped[uuid.UUID] = mapped_column(index=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(Text, server_default="")
    __table_args__ = (
        tenant_fk(["technician_id"], "technician_profiles"),
        CheckConstraint("end_at > start_at", name="interval_order"),
    )


class Property(TenantMixin, Base):
    __tablename__ = "properties"
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str] = mapped_column(Text)
    contact_instructions: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (org_id_unique(),)


class PropertyAccess(TenantMixin, Base):
    """Requesters may file requests only for properties they were granted (ASSET-03)."""

    __tablename__ = "property_access"
    property_id: Mapped[uuid.UUID] = mapped_column()
    user_id: Mapped[uuid.UUID] = mapped_column(index=True)
    __table_args__ = (
        tenant_fk(["property_id"], "properties"),
        ForeignKeyConstraint(
            ["organization_id", "user_id"],
            ["organization_memberships.organization_id", "organization_memberships.user_id"],
        ),
        UniqueConstraint("organization_id", "property_id", "user_id"),
    )


class Asset(TenantMixin, Base):
    __tablename__ = "assets"
    property_id: Mapped[uuid.UUID] = mapped_column(index=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column()
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    asset_type: Mapped[str | None] = mapped_column(String(120))
    serial_number: Mapped[str | None] = mapped_column(String(120))
    installed_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[AssetStatus] = mapped_column(enum(AssetStatus), server_default=AssetStatus.ACTIVE.value)
    notes: Mapped[str] = mapped_column(Text, server_default="")
    __table_args__ = (
        tenant_fk(["property_id"], "properties"),
        tenant_fk(["category_id"], "service_categories"),
        UniqueConstraint("organization_id", "code"),
        org_id_unique(),
    )


class MaintenancePlan(TenantMixin, Base):
    __tablename__ = "maintenance_plans"
    asset_id: Mapped[uuid.UUID] = mapped_column(index=True)
    category_id: Mapped[uuid.UUID] = mapped_column()
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    priority: Mapped[Priority] = mapped_column(enum(Priority))
    first_date: Mapped[date] = mapped_column(Date)
    recurrence: Mapped[Recurrence] = mapped_column(enum(Recurrence))
    is_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (
        tenant_fk(["asset_id"], "assets"),
        tenant_fk(["category_id"], "service_categories"),
        org_id_unique(),
    )


class ServiceRequest(TenantMixin, Base):
    __tablename__ = "service_requests"
    number: Mapped[int] = mapped_column(BigInteger, Identity(), unique=True)
    title: Mapped[str] = mapped_column(String(120))
    description: Mapped[str] = mapped_column(Text)
    category_id: Mapped[uuid.UUID] = mapped_column()
    property_id: Mapped[uuid.UUID] = mapped_column()
    asset_id: Mapped[uuid.UUID | None] = mapped_column()
    requester_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    priority: Mapped[Priority] = mapped_column(enum(Priority))
    status: Mapped[RequestStatus] = mapped_column(
        enum(RequestStatus), server_default=RequestStatus.SUBMITTED.value
    )
    preferred_start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    preferred_end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duplicate_of_id: Mapped[uuid.UUID | None] = mapped_column()
    maintenance_plan_id: Mapped[uuid.UUID | None] = mapped_column()
    occurrence_date: Mapped[date | None] = mapped_column(Date)
    sla_budget_minutes: Mapped[int] = mapped_column(Integer)
    sla_consumed_minutes: Mapped[int] = mapped_column(Integer, server_default="0")
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sla_at_risk_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sla_paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        tenant_fk(["category_id"], "service_categories"),
        tenant_fk(["property_id"], "properties"),
        tenant_fk(["asset_id"], "assets"),
        tenant_fk(["duplicate_of_id"], "service_requests"),
        tenant_fk(["maintenance_plan_id"], "maintenance_plans"),
        UniqueConstraint("maintenance_plan_id", "occurrence_date"),
        org_id_unique(),
        CheckConstraint("char_length(title) BETWEEN 5 AND 120", name="title_length"),
        CheckConstraint("char_length(description) BETWEEN 20 AND 3000", name="description_length"),
        CheckConstraint("sla_budget_minutes > 0", name="sla_budget_positive"),
        CheckConstraint(
            "preferred_end_at IS NULL OR preferred_end_at > preferred_start_at", name="preferred_order"
        ),
        CheckConstraint("(maintenance_plan_id IS NULL) = (occurrence_date IS NULL)", name="plan_occurrence"),
        Index("ix_service_requests_org_status", "organization_id", "status"),
        Index("ix_service_requests_org_requester", "organization_id", "requester_id"),
        Index("ix_service_requests_org_created", "organization_id", "created_at"),
        Index("ix_service_requests_org_sla_due", "organization_id", "sla_due_at"),
        Index("ix_service_requests_asset", "asset_id"),
        Index("ix_service_requests_org_priority_created", "organization_id", "priority", "created_at"),
        Index("ix_service_requests_org_property", "organization_id", "property_id"),
    )


class Assignment(TenantMixin, Base):
    __tablename__ = "assignments"
    request_id: Mapped[uuid.UUID] = mapped_column(index=True)
    technician_id: Mapped[uuid.UUID] = mapped_column()
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[AssignmentStatus] = mapped_column(
        enum(AssignmentStatus), server_default=AssignmentStatus.SCHEDULED.value
    )
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    ended_reason: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (
        tenant_fk(["request_id"], "service_requests"),
        tenant_fk(["technician_id"], "technician_profiles"),
        CheckConstraint("end_at >= start_at + interval '30 minutes'", name="min_duration"),
        ExcludeConstraint(
            ("technician_id", "="),
            (text("tstzrange(start_at, end_at, '[)')"), "&&"),
            name="ex_assignments_technician_overlap",
            using="gist",
            where=text("active"),
        ),
        Index("uq_assignments_active_request", "request_id", unique=True, postgresql_where=text("active")),
        Index("ix_assignments_org_tech_start", "organization_id", "technician_id", "start_at"),
    )


class AssetServiceHistory(TenantMixin, Base):
    __tablename__ = "asset_service_history"
    asset_id: Mapped[uuid.UUID] = mapped_column(index=True)
    request_id: Mapped[uuid.UUID] = mapped_column()
    technician_id: Mapped[uuid.UUID | None] = mapped_column()
    serviced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    outcome: Mapped[str] = mapped_column(Text)
    __table_args__ = (
        tenant_fk(["asset_id"], "assets"),
        tenant_fk(["request_id"], "service_requests"),
        tenant_fk(["technician_id"], "technician_profiles"),
    )


class Estimate(TenantMixin, Base):
    __tablename__ = "estimates"
    request_id: Mapped[uuid.UUID] = mapped_column(index=True)
    version: Mapped[int] = mapped_column(Integer)
    previous_id: Mapped[uuid.UUID | None] = mapped_column()
    status: Mapped[EstimateStatus] = mapped_column(
        enum(EstimateStatus), server_default=EstimateStatus.DRAFT.value
    )
    labor_minutes: Mapped[int] = mapped_column(Integer)
    labor_rate: Mapped[int] = mapped_column(BigInteger)
    labor_total: Mapped[int] = mapped_column(BigInteger)
    materials_total: Mapped[int] = mapped_column(BigInteger, server_default="0")
    total: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3), server_default="KGS")
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    rejection_reason: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (
        tenant_fk(["request_id"], "service_requests"),
        tenant_fk(["previous_id"], "estimates"),
        UniqueConstraint("request_id", "version"),
        org_id_unique(),
        CheckConstraint("labor_minutes >= 0 AND labor_rate >= 0 AND labor_total >= 0", name="labor_nonneg"),
        CheckConstraint("materials_total >= 0 AND total = labor_total + materials_total", name="total_sum"),
        CheckConstraint("currency = 'KGS'", name="currency_kgs"),
        CheckConstraint("status <> 'REJECTED' OR rejection_reason IS NOT NULL", name="rejection_reason"),
    )


class InventoryItem(TenantMixin, Base):
    __tablename__ = "inventory_items"
    code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str] = mapped_column(String(32))
    quantity: Mapped[int] = mapped_column(Integer, server_default="0")
    reorder_threshold: Mapped[int] = mapped_column(Integer, server_default="0")
    unit_price: Mapped[int] = mapped_column(BigInteger)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    __table_args__ = (
        UniqueConstraint("organization_id", "code"),
        org_id_unique(),
        CheckConstraint("quantity >= 0", name="quantity_nonneg"),
        CheckConstraint("reorder_threshold >= 0", name="threshold_nonneg"),
        CheckConstraint("unit_price >= 0", name="price_nonneg"),
    )


class EstimateLine(TenantMixin, Base):
    __tablename__ = "estimate_lines"
    estimate_id: Mapped[uuid.UUID] = mapped_column(index=True)
    inventory_item_id: Mapped[uuid.UUID | None] = mapped_column()
    description: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[int] = mapped_column(BigInteger)
    line_total: Mapped[int] = mapped_column(BigInteger)
    position: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    __table_args__ = (
        tenant_fk(["estimate_id"], "estimates"),
        tenant_fk(["inventory_item_id"], "inventory_items"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="price_nonneg"),
        CheckConstraint("line_total = quantity * unit_price", name="line_total"),
    )


class InventoryMovement(TenantMixin, Base):
    __tablename__ = "inventory_movements"
    item_id: Mapped[uuid.UUID] = mapped_column(index=True)
    delta: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (
        tenant_fk(["item_id"], "inventory_items"),
        CheckConstraint("delta <> 0", name="delta_nonzero"),
    )


class MaterialUsage(TenantMixin, Base):
    __tablename__ = "material_usages"
    request_id: Mapped[uuid.UUID] = mapped_column(index=True)
    item_id: Mapped[uuid.UUID] = mapped_column(index=True)
    technician_id: Mapped[uuid.UUID | None] = mapped_column()
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price_snapshot: Mapped[int] = mapped_column(BigInteger)
    total: Mapped[int] = mapped_column(BigInteger)
    client_command_id: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (
        tenant_fk(["request_id"], "service_requests"),
        tenant_fk(["item_id"], "inventory_items"),
        tenant_fk(["technician_id"], "technician_profiles"),
        UniqueConstraint("organization_id", "client_command_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price_snapshot >= 0 AND total = quantity * unit_price_snapshot", name="total"),
    )


class WorkNote(TenantMixin, Base):
    __tablename__ = "work_notes"
    request_id: Mapped[uuid.UUID] = mapped_column(index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    visibility: Mapped[NoteVisibility] = mapped_column(enum(NoteVisibility))
    body: Mapped[str] = mapped_column(Text)
    client_command_id: Mapped[str | None] = mapped_column(String(100))
    __table_args__ = (
        tenant_fk(["request_id"], "service_requests"),
        UniqueConstraint("organization_id", "client_command_id"),
        org_id_unique(),
        CheckConstraint("char_length(body) BETWEEN 1 AND 5000", name="body_length"),
    )


class EvidenceFile(TenantMixin, Base):
    __tablename__ = "evidence_files"
    request_id: Mapped[uuid.UUID] = mapped_column(index=True)
    note_id: Mapped[uuid.UUID | None] = mapped_column()
    kind: Mapped[FileKind] = mapped_column(enum(FileKind))
    storage_key: Mapped[str] = mapped_column(String(255), unique=True)
    original_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(32))
    size_bytes: Mapped[int] = mapped_column(Integer)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    __table_args__ = (
        tenant_fk(["request_id"], "service_requests"),
        tenant_fk(["note_id"], "work_notes"),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 10485760", name="size_limit"),
        CheckConstraint("content_type IN ('image/jpeg', 'image/png', 'image/webp')", name="content_type"),
    )


class Notification(TenantMixin, Base):
    __tablename__ = "notifications"
    recipient_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, server_default="")
    request_id: Mapped[uuid.UUID | None] = mapped_column()
    dedupe_key: Mapped[str | None] = mapped_column(String(200))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        tenant_fk(["request_id"], "service_requests"),
        UniqueConstraint("organization_id", "recipient_id", "dedupe_key"),
        Index("ix_notifications_org_recipient_created", "organization_id", "recipient_id", "created_at"),
        Index(
            "ix_notifications_recipient_unread",
            "recipient_id",
            "organization_id",
            postgresql_where=text("read_at IS NULL"),
        ),
    )


class Feedback(TenantMixin, Base):
    __tablename__ = "feedback"
    request_id: Mapped[uuid.UUID] = mapped_column(unique=True)
    requester_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    rating: Mapped[int] = mapped_column(SmallInteger)
    comment: Mapped[str] = mapped_column(Text, server_default="")
    __table_args__ = (
        tenant_fk(["request_id"], "service_requests"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
    )


class AuditEvent(IdMixin, Base):
    __tablename__ = "audit_events"
    organization_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizations.id"))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[str | None] = mapped_column(String(64))
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        Index("ix_audit_events_org_created", "organization_id", "created_at"),
        Index("ix_audit_events_org_entity", "organization_id", "entity_type", "entity_id"),
        Index(
            "ix_audit_events_org_after_request",
            "organization_id",
            text("(after ->> 'request_id')"),
            "created_at",
        ),
        Index(
            "ix_audit_login_failed_email",
            text("(after ->> 'email')"),
            "created_at",
            postgresql_where=text("action = 'auth.login_failed'"),
        ),
        Index(
            "ix_audit_login_failed_ip",
            text("(after ->> 'ip')"),
            "created_at",
            postgresql_where=text("action = 'auth.login_failed'"),
        ),
    )


class IdempotencyRecord(IdMixin, Base):
    __tablename__ = "idempotency_records"
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("organizations.id"))
    client_command_id: Mapped[str] = mapped_column(String(100))
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    command: Mapped[str] = mapped_column(String(64))
    payload_hash: Mapped[str] = mapped_column(String(64))
    status_code: Mapped[int] = mapped_column(SmallInteger)
    response: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("organization_id", "client_command_id"),)
