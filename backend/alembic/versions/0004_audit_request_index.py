"""audit lookup by related request

Revision ID: 0004
Revises: 0003
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_audit_events_org_after_request ON audit_events "
        "(organization_id, ((after ->> 'request_id')), created_at)"
    )
    op.create_index(
        "ix_notifications_recipient_unread",
        "notifications",
        ["recipient_id", "organization_id"],
        postgresql_where="read_at IS NULL",
    )


def downgrade() -> None:
    op.drop_index("ix_notifications_recipient_unread", table_name="notifications")
    op.execute("DROP INDEX ix_audit_events_org_after_request")
