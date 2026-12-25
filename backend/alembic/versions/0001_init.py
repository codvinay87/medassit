"""0001_init schema"""

from pathlib import Path

from alembic import op

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None

_SQL = (Path(__file__).parent / "0001_init.sql").read_text()


def upgrade() -> None:
    op.execute(_SQL)


def downgrade() -> None:
    op.execute(
        """
        DROP TABLE IF EXISTS idempotency_keys CASCADE;
        DROP TABLE IF EXISTS dashboard_events CASCADE;
        DROP TABLE IF EXISTS sync_logs CASCADE;
        DROP TABLE IF EXISTS outbox CASCADE;
        DROP TABLE IF EXISTS webhook_events CASCADE;
        DROP TABLE IF EXISTS task_costs CASCADE;
        DROP TABLE IF EXISTS cost_rates CASCADE;
        DROP TABLE IF EXISTS doc_chunks CASCADE;
        DROP TABLE IF EXISTS doc_sources CASCADE;
        DROP TABLE IF EXISTS ambulance_requests CASCADE;
        DROP TABLE IF EXISTS symptom_logs CASCADE;
        DROP TABLE IF EXISTS messages CASCADE;
        DROP TABLE IF EXISTS checkins CASCADE;
        DROP TABLE IF EXISTS ticket_events CASCADE;
        DROP TABLE IF EXISTS tickets CASCADE;
        DROP TABLE IF EXISTS calls CASCADE;
        DROP SEQUENCE IF EXISTS ticket_no_seq CASCADE;
        DROP TABLE IF EXISTS wallet_transactions CASCADE;
        DROP TABLE IF EXISTS wallets CASCADE;
        DROP TABLE IF EXISTS deliveries CASCADE;
        DROP TABLE IF EXISTS order_items CASCADE;
        DROP TABLE IF EXISTS orders CASCADE;
        DROP TABLE IF EXISTS medicines CASCADE;
        DROP TABLE IF EXISTS driver_locations CASCADE;
        DROP TABLE IF EXISTS store_staff CASCADE;
        DROP TABLE IF EXISTS stores CASCADE;
        DROP TABLE IF EXISTS addresses CASCADE;
        DROP TABLE IF EXISTS areas CASCADE;
        DROP TABLE IF EXISTS user_roles CASCADE;
        DROP TABLE IF EXISTS users CASCADE;
        DROP TABLE IF EXISTS roles CASCADE;
        DROP EXTENSION IF EXISTS vector;
        DROP EXTENSION IF EXISTS citext;
        DROP EXTENSION IF EXISTS pgcrypto;
        """
    )