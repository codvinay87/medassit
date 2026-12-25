"""0004_mcp_user — least-privilege role for MCP (O5)."""

from __future__ import annotations

import os

from alembic import op

revision = "0004_mcp_user"
down_revision = "0003_ambulance_sync_logs"
branch_labels = None
depends_on = None

_READ_TABLES = (
    "tickets",
    "ticket_events",
    "orders",
    "order_items",
    "users",
    "user_roles",
    "roles",
    "addresses",
    "areas",
    "medicines",
    "checkins",
    "task_costs",
    "cost_rates",
    "doc_sources",
    "doc_chunks",
    "outbox",
    "idempotency_keys",
)

_INSERT_TABLES = ("tickets", "ticket_events", "task_costs", "outbox", "checkins", "idempotency_keys")


def _escaped_password() -> str:
    raw = os.environ.get("MCP_USER_PASSWORD", "mcp-demo-password")
    return raw.replace("'", "''")


def upgrade() -> None:
    pwd = _escaped_password()
    op.execute(
        f"""
        DO $$
        BEGIN
          IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mcp_user') THEN
            CREATE ROLE mcp_user LOGIN PASSWORD '{pwd}';
          ELSE
            ALTER ROLE mcp_user PASSWORD '{pwd}';
          END IF;
        END
        $$
        """
    )
    op.execute(
        """
        DO $$
        DECLARE dbname text := current_database();
        BEGIN
          EXECUTE format('GRANT CONNECT ON DATABASE %I TO mcp_user', dbname);
        END
        $$
        """
    )
    op.execute("GRANT USAGE ON SCHEMA public TO mcp_user")
    for table in _READ_TABLES:
        op.execute(f"GRANT SELECT ON TABLE {table} TO mcp_user")
    for table in _INSERT_TABLES:
        op.execute(f"GRANT INSERT ON TABLE {table} TO mcp_user")
    op.execute("GRANT USAGE, SELECT ON SEQUENCE ticket_no_seq TO mcp_user")
    op.execute("GRANT USAGE, SELECT ON SEQUENCE ticket_events_id_seq TO mcp_user")


def downgrade() -> None:
    op.execute("REVOKE ALL ON SCHEMA public FROM mcp_user")
    op.execute("DROP ROLE IF EXISTS mcp_user")