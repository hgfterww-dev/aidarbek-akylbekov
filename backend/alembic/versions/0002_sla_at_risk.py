"""sla at-risk instant and request search index

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("service_requests", sa.Column("sla_at_risk_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index(
        "ix_service_requests_org_priority_created",
        "service_requests",
        ["organization_id", "priority", "created_at"],
    )
    op.create_index(
        "ix_service_requests_org_property", "service_requests", ["organization_id", "property_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_service_requests_org_property", table_name="service_requests")
    op.drop_index("ix_service_requests_org_priority_created", table_name="service_requests")
    op.drop_column("service_requests", "sla_at_risk_at")
