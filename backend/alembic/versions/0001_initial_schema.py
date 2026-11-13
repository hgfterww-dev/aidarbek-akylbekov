"""initial schema

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "organizations",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("timezone", sa.String(length=64), server_default="Asia/Bishkek", nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="KGS", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("currency = 'KGS'", name=op.f("ck_organizations_currency_kgs")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organizations")),
        sa.UniqueConstraint("slug", name=op.f("uq_organizations_slug")),
    )
    op.create_table(
        "users",
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("full_name", sa.String(length=200), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index("uq_users_email_lower", "users", [sa.literal_column("lower(email)")], unique=True)
    op.create_table(
        "audit_events",
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=True),
        sa.Column("before", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("after", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], name=op.f("fk_audit_events_actor_id_users")),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_audit_events_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_events")),
    )
    op.create_index(
        "ix_audit_events_org_created", "audit_events", ["organization_id", "created_at"], unique=False
    )
    op.create_index(
        "ix_audit_events_org_entity",
        "audit_events",
        ["organization_id", "entity_type", "entity_id"],
        unique=False,
    )
    op.create_table(
        "business_hours",
        sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("opens_at", sa.Time(), nullable=False),
        sa.Column("closes_at", sa.Time(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("closes_at > opens_at", name=op.f("ck_business_hours_interval_order")),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name=op.f("ck_business_hours_weekday_range")),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_business_hours_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_hours")),
    )
    op.create_index(
        op.f("ix_business_hours_organization_id"), "business_hours", ["organization_id"], unique=False
    )
    op.create_table(
        "holidays",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name=op.f("fk_holidays_organization_id_organizations")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_holidays")),
        sa.UniqueConstraint("organization_id", "day", name=op.f("uq_holidays_organization_id_day")),
    )
    op.create_index(op.f("ix_holidays_organization_id"), "holidays", ["organization_id"], unique=False)
    op.create_table(
        "idempotency_records",
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("client_command_id", sa.String(length=100), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("command", sa.String(length=64), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("status_code", sa.SmallInteger(), nullable=False),
        sa.Column("response", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_idempotency_records_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_idempotency_records_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_idempotency_records")),
        sa.UniqueConstraint(
            "organization_id",
            "client_command_id",
            name=op.f("uq_idempotency_records_organization_id_client_command_id"),
        ),
    )
    op.create_table(
        "inventory_items",
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.Integer(), server_default="0", nullable=False),
        sa.Column("reorder_threshold", sa.Integer(), server_default="0", nullable=False),
        sa.Column("unit_price", sa.BigInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("quantity >= 0", name=op.f("ck_inventory_items_quantity_nonneg")),
        sa.CheckConstraint("reorder_threshold >= 0", name=op.f("ck_inventory_items_threshold_nonneg")),
        sa.CheckConstraint("unit_price >= 0", name=op.f("ck_inventory_items_price_nonneg")),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_inventory_items_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory_items")),
        sa.UniqueConstraint("organization_id", "code", name=op.f("uq_inventory_items_organization_id_code")),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_inventory_items_organization_id_id")),
    )
    op.create_index(
        op.f("ix_inventory_items_organization_id"), "inventory_items", ["organization_id"], unique=False
    )
    op.create_table(
        "organization_memberships",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "role",
            sa.Enum(
                "REQUESTER",
                "DISPATCHER",
                "ADMIN",
                "TECHNICIAN",
                name="role",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_organization_memberships_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_organization_memberships_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organization_memberships")),
        sa.UniqueConstraint(
            "organization_id", "id", name=op.f("uq_organization_memberships_organization_id_id")
        ),
        sa.UniqueConstraint(
            "organization_id", "user_id", name=op.f("uq_organization_memberships_organization_id_user_id")
        ),
    )
    op.create_index(
        op.f("ix_organization_memberships_organization_id"),
        "organization_memberships",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_organization_memberships_user_id"), "organization_memberships", ["user_id"], unique=False
    )
    op.create_table(
        "properties",
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("contact_instructions", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_properties_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_properties")),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_properties_organization_id_id")),
    )
    op.create_index(op.f("ix_properties_organization_id"), "properties", ["organization_id"], unique=False)
    op.create_table(
        "service_categories",
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column(
            "required_skills", postgresql.ARRAY(sa.String(length=64)), server_default="{}", nullable=False
        ),
        sa.Column("default_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("default_duration_minutes >= 30", name=op.f("ck_service_categories_duration_min")),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_service_categories_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_categories")),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_service_categories_organization_id_id")),
        sa.UniqueConstraint(
            "organization_id", "name", name=op.f("uq_service_categories_organization_id_name")
        ),
    )
    op.create_index(
        op.f("ix_service_categories_organization_id"), "service_categories", ["organization_id"], unique=False
    )
    op.create_table(
        "technician_profiles",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_technician_profiles_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_technician_profiles_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_technician_profiles")),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_technician_profiles_organization_id_id")),
        sa.UniqueConstraint(
            "organization_id", "user_id", name=op.f("uq_technician_profiles_organization_id_user_id")
        ),
    )
    op.create_index(
        op.f("ix_technician_profiles_organization_id"),
        "technician_profiles",
        ["organization_id"],
        unique=False,
    )
    op.create_index(op.f("ix_technician_profiles_user_id"), "technician_profiles", ["user_id"], unique=False)
    op.create_table(
        "user_sessions",
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_user_sessions_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_sessions_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_sessions_token_hash")),
    )
    op.create_index(op.f("ix_user_sessions_user_id"), "user_sessions", ["user_id"], unique=False)
    op.create_table(
        "assets",
        sa.Column("property_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("asset_type", sa.String(length=120), nullable=True),
        sa.Column("serial_number", sa.String(length=120), nullable=True),
        sa.Column("installed_on", sa.Date(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "ACTIVE",
                "OUT_OF_SERVICE",
                "RETIRED",
                name="assetstatus",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column("notes", sa.Text(), server_default="", nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id", "category_id"],
            ["service_categories.organization_id", "service_categories.id"],
            name=op.f("fk_assets_organization_id_category_id_service_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "property_id"],
            ["properties.organization_id", "properties.id"],
            name=op.f("fk_assets_organization_id_property_id_properties"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name=op.f("fk_assets_organization_id_organizations")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assets")),
        sa.UniqueConstraint("organization_id", "code", name=op.f("uq_assets_organization_id_code")),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_assets_organization_id_id")),
    )
    op.create_index(op.f("ix_assets_organization_id"), "assets", ["organization_id"], unique=False)
    op.create_index(op.f("ix_assets_property_id"), "assets", ["property_id"], unique=False)
    op.create_table(
        "inventory_movements",
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("delta", sa.Integer(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("delta <> 0", name=op.f("ck_inventory_movements_delta_nonzero")),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_inventory_movements_actor_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "item_id"],
            ["inventory_items.organization_id", "inventory_items.id"],
            name=op.f("fk_inventory_movements_organization_id_item_id_inventory_items"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_inventory_movements_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory_movements")),
    )
    op.create_index(op.f("ix_inventory_movements_item_id"), "inventory_movements", ["item_id"], unique=False)
    op.create_index(
        op.f("ix_inventory_movements_organization_id"),
        "inventory_movements",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "technician_availability",
        sa.Column("technician_id", sa.Uuid(), nullable=False),
        sa.Column("weekday", sa.SmallInteger(), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("end_time > start_time", name=op.f("ck_technician_availability_interval_order")),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name=op.f("ck_technician_availability_weekday_range")),
        sa.ForeignKeyConstraint(
            ["organization_id", "technician_id"],
            ["technician_profiles.organization_id", "technician_profiles.id"],
            name=op.f("fk_technician_availability_organization_id_technician_id_technician_profiles"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_technician_availability_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_technician_availability")),
    )
    op.create_index(
        op.f("ix_technician_availability_organization_id"),
        "technician_availability",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technician_availability_technician_id"),
        "technician_availability",
        ["technician_id"],
        unique=False,
    )
    op.create_table(
        "technician_skills",
        sa.Column("technician_id", sa.Uuid(), nullable=False),
        sa.Column("skill", sa.String(length=64), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id", "technician_id"],
            ["technician_profiles.organization_id", "technician_profiles.id"],
            name=op.f("fk_technician_skills_organization_id_technician_id_technician_profiles"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_technician_skills_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_technician_skills")),
        sa.UniqueConstraint("technician_id", "skill", name=op.f("uq_technician_skills_technician_id_skill")),
    )
    op.create_index(
        op.f("ix_technician_skills_organization_id"), "technician_skills", ["organization_id"], unique=False
    )
    op.create_table(
        "technician_time_off",
        sa.Column("technician_id", sa.Uuid(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.Text(), server_default="", nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("end_at > start_at", name=op.f("ck_technician_time_off_interval_order")),
        sa.ForeignKeyConstraint(
            ["organization_id", "technician_id"],
            ["technician_profiles.organization_id", "technician_profiles.id"],
            name=op.f("fk_technician_time_off_organization_id_technician_id_technician_profiles"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_technician_time_off_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_technician_time_off")),
    )
    op.create_index(
        op.f("ix_technician_time_off_organization_id"),
        "technician_time_off",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_technician_time_off_technician_id"), "technician_time_off", ["technician_id"], unique=False
    )
    op.create_table(
        "maintenance_plans",
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column(
            "priority",
            sa.Enum(
                "LOW", "NORMAL", "HIGH", name="priority", native_enum=False, create_constraint=True, length=32
            ),
            nullable=False,
        ),
        sa.Column("first_date", sa.Date(), nullable=False),
        sa.Column(
            "recurrence",
            sa.Enum(
                "WEEKLY", "MONTHLY", name="recurrence", native_enum=False, create_constraint=True, length=32
            ),
            nullable=False,
        ),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_maintenance_plans_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "asset_id"],
            ["assets.organization_id", "assets.id"],
            name=op.f("fk_maintenance_plans_organization_id_asset_id_assets"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "category_id"],
            ["service_categories.organization_id", "service_categories.id"],
            name=op.f("fk_maintenance_plans_organization_id_category_id_service_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_maintenance_plans_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_maintenance_plans")),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_maintenance_plans_organization_id_id")),
    )
    op.create_index(op.f("ix_maintenance_plans_asset_id"), "maintenance_plans", ["asset_id"], unique=False)
    op.create_index(
        op.f("ix_maintenance_plans_organization_id"), "maintenance_plans", ["organization_id"], unique=False
    )
    op.create_table(
        "service_requests",
        sa.Column("number", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("category_id", sa.Uuid(), nullable=False),
        sa.Column("property_id", sa.Uuid(), nullable=False),
        sa.Column("asset_id", sa.Uuid(), nullable=True),
        sa.Column("requester_id", sa.Uuid(), nullable=False),
        sa.Column(
            "priority",
            sa.Enum(
                "LOW", "NORMAL", "HIGH", name="priority", native_enum=False, create_constraint=True, length=32
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.Enum(
                "SUBMITTED",
                "TRIAGED",
                "SCHEDULED",
                "ACCEPTED",
                "IN_PROGRESS",
                "BLOCKED",
                "COMPLETED",
                "REOPENED",
                "CLOSED",
                "CANCELED",
                name="requeststatus",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="SUBMITTED",
            nullable=False,
        ),
        sa.Column("preferred_start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("preferred_end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duplicate_of_id", sa.Uuid(), nullable=True),
        sa.Column("maintenance_plan_id", sa.Uuid(), nullable=True),
        sa.Column("occurrence_date", sa.Date(), nullable=True),
        sa.Column("sla_budget_minutes", sa.Integer(), nullable=False),
        sa.Column("sla_consumed_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("sla_due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sla_paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("escalated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(maintenance_plan_id IS NULL) = (occurrence_date IS NULL)",
            name=op.f("ck_service_requests_plan_occurrence"),
        ),
        sa.CheckConstraint(
            "char_length(description) BETWEEN 20 AND 3000",
            name=op.f("ck_service_requests_description_length"),
        ),
        sa.CheckConstraint(
            "char_length(title) BETWEEN 5 AND 120", name=op.f("ck_service_requests_title_length")
        ),
        sa.CheckConstraint(
            "preferred_end_at IS NULL OR preferred_end_at > preferred_start_at",
            name=op.f("ck_service_requests_preferred_order"),
        ),
        sa.CheckConstraint("sla_budget_minutes > 0", name=op.f("ck_service_requests_sla_budget_positive")),
        sa.ForeignKeyConstraint(
            ["organization_id", "asset_id"],
            ["assets.organization_id", "assets.id"],
            name=op.f("fk_service_requests_organization_id_asset_id_assets"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "category_id"],
            ["service_categories.organization_id", "service_categories.id"],
            name=op.f("fk_service_requests_organization_id_category_id_service_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "duplicate_of_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_service_requests_organization_id_duplicate_of_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "maintenance_plan_id"],
            ["maintenance_plans.organization_id", "maintenance_plans.id"],
            name=op.f("fk_service_requests_organization_id_maintenance_plan_id_maintenance_plans"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "property_id"],
            ["properties.organization_id", "properties.id"],
            name=op.f("fk_service_requests_organization_id_property_id_properties"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_service_requests_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(
            ["requester_id"], ["users.id"], name=op.f("fk_service_requests_requester_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_service_requests")),
        sa.UniqueConstraint(
            "maintenance_plan_id",
            "occurrence_date",
            name=op.f("uq_service_requests_maintenance_plan_id_occurrence_date"),
        ),
        sa.UniqueConstraint("number", name=op.f("uq_service_requests_number")),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_service_requests_organization_id_id")),
    )
    op.create_index("ix_service_requests_asset", "service_requests", ["asset_id"], unique=False)
    op.create_index(
        "ix_service_requests_org_created", "service_requests", ["organization_id", "created_at"], unique=False
    )
    op.create_index(
        "ix_service_requests_org_requester",
        "service_requests",
        ["organization_id", "requester_id"],
        unique=False,
    )
    op.create_index(
        "ix_service_requests_org_sla_due", "service_requests", ["organization_id", "sla_due_at"], unique=False
    )
    op.create_index(
        "ix_service_requests_org_status", "service_requests", ["organization_id", "status"], unique=False
    )
    op.create_index(
        op.f("ix_service_requests_organization_id"), "service_requests", ["organization_id"], unique=False
    )
    op.create_table(
        "asset_service_history",
        sa.Column("asset_id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("technician_id", sa.Uuid(), nullable=True),
        sa.Column("serviced_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id", "asset_id"],
            ["assets.organization_id", "assets.id"],
            name=op.f("fk_asset_service_history_organization_id_asset_id_assets"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "request_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_asset_service_history_organization_id_request_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "technician_id"],
            ["technician_profiles.organization_id", "technician_profiles.id"],
            name=op.f("fk_asset_service_history_organization_id_technician_id_technician_profiles"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_asset_service_history_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_asset_service_history")),
    )
    op.create_index(
        op.f("ix_asset_service_history_asset_id"), "asset_service_history", ["asset_id"], unique=False
    )
    op.create_index(
        op.f("ix_asset_service_history_organization_id"),
        "asset_service_history",
        ["organization_id"],
        unique=False,
    )
    op.create_table(
        "assignments",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("technician_id", sa.Uuid(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "SCHEDULED",
                "ACCEPTED",
                "IN_PROGRESS",
                "DECLINED",
                "UNASSIGNED",
                "COMPLETED",
                "CANCELED",
                name="assignmentstatus",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="SCHEDULED",
            nullable=False,
        ),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("assigned_by", sa.Uuid(), nullable=True),
        sa.Column("ended_reason", sa.Text(), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        postgresql.ExcludeConstraint(
            (sa.column("technician_id"), "="),
            (sa.text("tstzrange(start_at, end_at, '[)')"), "&&"),
            where=sa.text("active"),
            using="gist",
            name="ex_assignments_technician_overlap",
        ),
        sa.CheckConstraint(
            "end_at >= start_at + interval '30 minutes'", name=op.f("ck_assignments_min_duration")
        ),
        sa.ForeignKeyConstraint(["assigned_by"], ["users.id"], name=op.f("fk_assignments_assigned_by_users")),
        sa.ForeignKeyConstraint(
            ["organization_id", "request_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_assignments_organization_id_request_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "technician_id"],
            ["technician_profiles.organization_id", "technician_profiles.id"],
            name=op.f("fk_assignments_organization_id_technician_id_technician_profiles"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_assignments_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assignments")),
    )
    op.create_index(
        "ix_assignments_org_tech_start",
        "assignments",
        ["organization_id", "technician_id", "start_at"],
        unique=False,
    )
    op.create_index(op.f("ix_assignments_organization_id"), "assignments", ["organization_id"], unique=False)
    op.create_index(op.f("ix_assignments_request_id"), "assignments", ["request_id"], unique=False)
    op.create_index(
        "uq_assignments_active_request",
        "assignments",
        ["request_id"],
        unique=True,
        postgresql_where=sa.text("active"),
    )
    op.create_table(
        "estimates",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("previous_id", sa.Uuid(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "DRAFT",
                "AWAITING_APPROVAL",
                "APPROVED",
                "REJECTED",
                "SUPERSEDED",
                name="estimatestatus",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            server_default="DRAFT",
            nullable=False,
        ),
        sa.Column("labor_minutes", sa.Integer(), nullable=False),
        sa.Column("labor_rate", sa.BigInteger(), nullable=False),
        sa.Column("labor_total", sa.BigInteger(), nullable=False),
        sa.Column("materials_total", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("total", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), server_default="KGS", nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("decided_by", sa.Uuid(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("currency = 'KGS'", name=op.f("ck_estimates_currency_kgs")),
        sa.CheckConstraint(
            "status <> 'REJECTED' OR rejection_reason IS NOT NULL", name=op.f("ck_estimates_rejection_reason")
        ),
        sa.CheckConstraint(
            "labor_minutes >= 0 AND labor_rate >= 0 AND labor_total >= 0",
            name=op.f("ck_estimates_labor_nonneg"),
        ),
        sa.CheckConstraint(
            "materials_total >= 0 AND total = labor_total + materials_total",
            name=op.f("ck_estimates_total_sum"),
        ),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name=op.f("fk_estimates_created_by_users")),
        sa.ForeignKeyConstraint(["decided_by"], ["users.id"], name=op.f("fk_estimates_decided_by_users")),
        sa.ForeignKeyConstraint(
            ["organization_id", "previous_id"],
            ["estimates.organization_id", "estimates.id"],
            name=op.f("fk_estimates_organization_id_previous_id_estimates"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "request_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_estimates_organization_id_request_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name=op.f("fk_estimates_organization_id_organizations")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_estimates")),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_estimates_organization_id_id")),
        sa.UniqueConstraint("request_id", "version", name=op.f("uq_estimates_request_id_version")),
    )
    op.create_index(op.f("ix_estimates_organization_id"), "estimates", ["organization_id"], unique=False)
    op.create_index(op.f("ix_estimates_request_id"), "estimates", ["request_id"], unique=False)
    op.create_table(
        "feedback",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("requester_id", sa.Uuid(), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("comment", sa.Text(), server_default="", nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name=op.f("ck_feedback_rating_range")),
        sa.ForeignKeyConstraint(
            ["organization_id", "request_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_feedback_organization_id_request_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"], ["organizations.id"], name=op.f("fk_feedback_organization_id_organizations")
        ),
        sa.ForeignKeyConstraint(["requester_id"], ["users.id"], name=op.f("fk_feedback_requester_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_feedback")),
        sa.UniqueConstraint("request_id", name=op.f("uq_feedback_request_id")),
    )
    op.create_index(op.f("ix_feedback_organization_id"), "feedback", ["organization_id"], unique=False)
    op.create_table(
        "material_usages",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("technician_id", sa.Uuid(), nullable=True),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price_snapshot", sa.BigInteger(), nullable=False),
        sa.Column("total", sa.BigInteger(), nullable=False),
        sa.Column("client_command_id", sa.String(length=100), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_material_usages_quantity_positive")),
        sa.CheckConstraint(
            "unit_price_snapshot >= 0 AND total = quantity * unit_price_snapshot",
            name=op.f("ck_material_usages_total"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_material_usages_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "item_id"],
            ["inventory_items.organization_id", "inventory_items.id"],
            name=op.f("fk_material_usages_organization_id_item_id_inventory_items"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "request_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_material_usages_organization_id_request_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "technician_id"],
            ["technician_profiles.organization_id", "technician_profiles.id"],
            name=op.f("fk_material_usages_organization_id_technician_id_technician_profiles"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_material_usages_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_material_usages")),
        sa.UniqueConstraint(
            "organization_id",
            "client_command_id",
            name=op.f("uq_material_usages_organization_id_client_command_id"),
        ),
    )
    op.create_index(op.f("ix_material_usages_item_id"), "material_usages", ["item_id"], unique=False)
    op.create_index(
        op.f("ix_material_usages_organization_id"), "material_usages", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_material_usages_request_id"), "material_usages", ["request_id"], unique=False)
    op.create_table(
        "notifications",
        sa.Column("recipient_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), server_default="", nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=True),
        sa.Column("dedupe_key", sa.String(length=200), nullable=True),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id", "request_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_notifications_organization_id_request_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_notifications_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(
            ["recipient_id"], ["users.id"], name=op.f("fk_notifications_recipient_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
        sa.UniqueConstraint(
            "organization_id",
            "recipient_id",
            "dedupe_key",
            name=op.f("uq_notifications_organization_id_recipient_id_dedupe_key"),
        ),
    )
    op.create_index(
        "ix_notifications_org_recipient_created",
        "notifications",
        ["organization_id", "recipient_id", "created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_notifications_organization_id"), "notifications", ["organization_id"], unique=False
    )
    op.create_table(
        "work_notes",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=False),
        sa.Column(
            "visibility",
            sa.Enum(
                "PUBLIC",
                "INTERNAL",
                name="notevisibility",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("client_command_id", sa.String(length=100), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("char_length(body) BETWEEN 1 AND 5000", name=op.f("ck_work_notes_body_length")),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], name=op.f("fk_work_notes_author_id_users")),
        sa.ForeignKeyConstraint(
            ["organization_id", "request_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_work_notes_organization_id_request_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_work_notes_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_work_notes")),
        sa.UniqueConstraint(
            "organization_id",
            "client_command_id",
            name=op.f("uq_work_notes_organization_id_client_command_id"),
        ),
        sa.UniqueConstraint("organization_id", "id", name=op.f("uq_work_notes_organization_id_id")),
    )
    op.create_index(op.f("ix_work_notes_organization_id"), "work_notes", ["organization_id"], unique=False)
    op.create_index(op.f("ix_work_notes_request_id"), "work_notes", ["request_id"], unique=False)
    op.create_table(
        "estimate_lines",
        sa.Column("estimate_id", sa.Uuid(), nullable=False),
        sa.Column("inventory_item_id", sa.Uuid(), nullable=True),
        sa.Column("description", sa.String(length=200), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.BigInteger(), nullable=False),
        sa.Column("line_total", sa.BigInteger(), nullable=False),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("line_total = quantity * unit_price", name=op.f("ck_estimate_lines_line_total")),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_estimate_lines_quantity_positive")),
        sa.CheckConstraint("unit_price >= 0", name=op.f("ck_estimate_lines_price_nonneg")),
        sa.ForeignKeyConstraint(
            ["organization_id", "estimate_id"],
            ["estimates.organization_id", "estimates.id"],
            name=op.f("fk_estimate_lines_organization_id_estimate_id_estimates"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "inventory_item_id"],
            ["inventory_items.organization_id", "inventory_items.id"],
            name=op.f("fk_estimate_lines_organization_id_inventory_item_id_inventory_items"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_estimate_lines_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_estimate_lines")),
    )
    op.create_index(op.f("ix_estimate_lines_estimate_id"), "estimate_lines", ["estimate_id"], unique=False)
    op.create_index(
        op.f("ix_estimate_lines_organization_id"), "estimate_lines", ["organization_id"], unique=False
    )
    op.create_table(
        "evidence_files",
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("note_id", sa.Uuid(), nullable=True),
        sa.Column(
            "kind",
            sa.Enum(
                "INTAKE",
                "COMPLETION",
                "NOTE",
                name="filekind",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("storage_key", sa.String(length=255), nullable=False),
        sa.Column("original_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=32), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("uploaded_by", sa.Uuid(), nullable=True),
        sa.Column("organization_id", sa.Uuid(), nullable=False),
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "content_type IN ('image/jpeg', 'image/png', 'image/webp')",
            name=op.f("ck_evidence_files_content_type"),
        ),
        sa.CheckConstraint(
            "size_bytes > 0 AND size_bytes <= 10485760", name=op.f("ck_evidence_files_size_limit")
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "note_id"],
            ["work_notes.organization_id", "work_notes.id"],
            name=op.f("fk_evidence_files_organization_id_note_id_work_notes"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "request_id"],
            ["service_requests.organization_id", "service_requests.id"],
            name=op.f("fk_evidence_files_organization_id_request_id_service_requests"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_evidence_files_organization_id_organizations"),
        ),
        sa.ForeignKeyConstraint(
            ["uploaded_by"], ["users.id"], name=op.f("fk_evidence_files_uploaded_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_evidence_files")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_evidence_files_storage_key")),
    )
    op.create_index(
        op.f("ix_evidence_files_organization_id"), "evidence_files", ["organization_id"], unique=False
    )
    op.create_index(op.f("ix_evidence_files_request_id"), "evidence_files", ["request_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_evidence_files_request_id"), table_name="evidence_files")
    op.drop_index(op.f("ix_evidence_files_organization_id"), table_name="evidence_files")
    op.drop_table("evidence_files")
    op.drop_index(op.f("ix_estimate_lines_organization_id"), table_name="estimate_lines")
    op.drop_index(op.f("ix_estimate_lines_estimate_id"), table_name="estimate_lines")
    op.drop_table("estimate_lines")
    op.drop_index(op.f("ix_work_notes_request_id"), table_name="work_notes")
    op.drop_index(op.f("ix_work_notes_organization_id"), table_name="work_notes")
    op.drop_table("work_notes")
    op.drop_index(op.f("ix_notifications_organization_id"), table_name="notifications")
    op.drop_index("ix_notifications_org_recipient_created", table_name="notifications")
    op.drop_table("notifications")
    op.drop_index(op.f("ix_material_usages_request_id"), table_name="material_usages")
    op.drop_index(op.f("ix_material_usages_organization_id"), table_name="material_usages")
    op.drop_index(op.f("ix_material_usages_item_id"), table_name="material_usages")
    op.drop_table("material_usages")
    op.drop_index(op.f("ix_feedback_organization_id"), table_name="feedback")
    op.drop_table("feedback")
    op.drop_index(op.f("ix_estimates_request_id"), table_name="estimates")
    op.drop_index(op.f("ix_estimates_organization_id"), table_name="estimates")
    op.drop_table("estimates")
    op.drop_index(
        "uq_assignments_active_request", table_name="assignments", postgresql_where=sa.text("active")
    )
    op.drop_index(op.f("ix_assignments_request_id"), table_name="assignments")
    op.drop_index(op.f("ix_assignments_organization_id"), table_name="assignments")
    op.drop_index("ix_assignments_org_tech_start", table_name="assignments")
    op.drop_table("assignments")
    op.drop_index(op.f("ix_asset_service_history_organization_id"), table_name="asset_service_history")
    op.drop_index(op.f("ix_asset_service_history_asset_id"), table_name="asset_service_history")
    op.drop_table("asset_service_history")
    op.drop_index(op.f("ix_service_requests_organization_id"), table_name="service_requests")
    op.drop_index("ix_service_requests_org_status", table_name="service_requests")
    op.drop_index("ix_service_requests_org_sla_due", table_name="service_requests")
    op.drop_index("ix_service_requests_org_requester", table_name="service_requests")
    op.drop_index("ix_service_requests_org_created", table_name="service_requests")
    op.drop_index("ix_service_requests_asset", table_name="service_requests")
    op.drop_table("service_requests")
    op.drop_index(op.f("ix_maintenance_plans_organization_id"), table_name="maintenance_plans")
    op.drop_index(op.f("ix_maintenance_plans_asset_id"), table_name="maintenance_plans")
    op.drop_table("maintenance_plans")
    op.drop_index(op.f("ix_technician_time_off_technician_id"), table_name="technician_time_off")
    op.drop_index(op.f("ix_technician_time_off_organization_id"), table_name="technician_time_off")
    op.drop_table("technician_time_off")
    op.drop_index(op.f("ix_technician_skills_organization_id"), table_name="technician_skills")
    op.drop_table("technician_skills")
    op.drop_index(op.f("ix_technician_availability_technician_id"), table_name="technician_availability")
    op.drop_index(op.f("ix_technician_availability_organization_id"), table_name="technician_availability")
    op.drop_table("technician_availability")
    op.drop_index(op.f("ix_inventory_movements_organization_id"), table_name="inventory_movements")
    op.drop_index(op.f("ix_inventory_movements_item_id"), table_name="inventory_movements")
    op.drop_table("inventory_movements")
    op.drop_index(op.f("ix_assets_property_id"), table_name="assets")
    op.drop_index(op.f("ix_assets_organization_id"), table_name="assets")
    op.drop_table("assets")
    op.drop_index(op.f("ix_user_sessions_user_id"), table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_index(op.f("ix_technician_profiles_user_id"), table_name="technician_profiles")
    op.drop_index(op.f("ix_technician_profiles_organization_id"), table_name="technician_profiles")
    op.drop_table("technician_profiles")
    op.drop_index(op.f("ix_service_categories_organization_id"), table_name="service_categories")
    op.drop_table("service_categories")
    op.drop_index(op.f("ix_properties_organization_id"), table_name="properties")
    op.drop_table("properties")
    op.drop_index(op.f("ix_organization_memberships_user_id"), table_name="organization_memberships")
    op.drop_index(op.f("ix_organization_memberships_organization_id"), table_name="organization_memberships")
    op.drop_table("organization_memberships")
    op.drop_index(op.f("ix_inventory_items_organization_id"), table_name="inventory_items")
    op.drop_table("inventory_items")
    op.drop_table("idempotency_records")
    op.drop_index(op.f("ix_holidays_organization_id"), table_name="holidays")
    op.drop_table("holidays")
    op.drop_index(op.f("ix_business_hours_organization_id"), table_name="business_hours")
    op.drop_table("business_hours")
    op.drop_index("ix_audit_events_org_entity", table_name="audit_events")
    op.drop_index("ix_audit_events_org_created", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("uq_users_email_lower", table_name="users")
    op.drop_table("users")
    op.drop_table("organizations")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
