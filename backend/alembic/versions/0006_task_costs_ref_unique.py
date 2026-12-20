"""Unique task_costs per (cost_type, ref_id) when ref_id present (n8n retry dedupe)."""

from alembic import op

revision = "0006_task_costs_ref_unique"
down_revision = "0005_mcp_user_insert_sequences"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_task_costs_cost_type_ref_id
        ON task_costs (cost_type, ref_id)
        WHERE ref_id IS NOT NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_task_costs_cost_type_ref_id")