"""indexes for failed-login throttling

Revision ID: 0005
Revises: 0004
"""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_audit_login_failed_email ON audit_events (((after ->> 'email')), created_at) "
        "WHERE action = 'auth.login_failed'"
    )
    op.execute(
        "CREATE INDEX ix_audit_login_failed_ip ON audit_events (((after ->> 'ip')), created_at) "
        "WHERE action = 'auth.login_failed'"
    )


def downgrade() -> None:
    op.execute("DROP INDEX ix_audit_login_failed_ip")
    op.execute("DROP INDEX ix_audit_login_failed_email")
