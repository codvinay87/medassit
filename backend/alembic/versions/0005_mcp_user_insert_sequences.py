"""0005 — sequence USAGE for mcp_user INSERT paths (ticket_no, ticket_events id)."""

from alembic import op

revision = "0005_mcp_user_insert_sequences"
down_revision = "0004_mcp_user"
branch_labels = None
depends_on = None

# Tables mcp_user may INSERT: tickets (uuid + ticket_no_seq), ticket_events (bigserial),
# task_costs/outbox/checkins/idempotency_keys (uuid or text PK — no id sequence).
_MCP_SEQUENCES = ("ticket_no_seq", "ticket_events_id_seq")


def upgrade() -> None:
    for seq in _MCP_SEQUENCES:
        op.execute(f"GRANT USAGE, SELECT ON SEQUENCE {seq} TO mcp_user")


def downgrade() -> None:
    for seq in _MCP_SEQUENCES:
        op.execute(f"REVOKE ALL ON SEQUENCE {seq} FROM mcp_user")