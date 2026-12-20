"""Allow messages.status skipped (WhatsApp disabled channel)."""

from alembic import op

revision = "0008_messages_skipped_status"
down_revision = "0007_doc_chunks_embedding_model"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE messages DROP CONSTRAINT IF EXISTS messages_status_check")
    op.execute(
        """
        ALTER TABLE messages ADD CONSTRAINT messages_status_check
        CHECK (status IN ('queued','sent','delivered','read','failed','received','skipped'))
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE messages DROP CONSTRAINT IF EXISTS messages_status_check")
    op.execute(
        """
        ALTER TABLE messages ADD CONSTRAINT messages_status_check
        CHECK (status IN ('queued','sent','delivered','read','failed','received'))
        """
    )