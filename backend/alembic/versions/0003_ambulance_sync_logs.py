"""0003_ambulance_sync_logs — active-driver unique index + sync_logs.webhook_event_id"""

from alembic import op

revision = "0003_ambulance_sync_logs"
down_revision = "0002_seed_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE sync_logs
        ADD COLUMN IF NOT EXISTS webhook_event_id uuid
          REFERENCES webhook_events(id) ON DELETE SET NULL
        """
    )
    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_ambulance_requests_active_driver
        ON ambulance_requests (driver_id)
        WHERE status IN ('REQUESTED','ASSIGNED','EN_ROUTE','ARRIVED')
          AND driver_id IS NOT NULL
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_ambulance_requests_active_driver")
    op.execute("ALTER TABLE sync_logs DROP COLUMN IF EXISTS webhook_event_id")