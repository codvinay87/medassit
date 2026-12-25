"""Add embedding_model to doc_chunks for provider/model-aware vector search."""

from alembic import op

revision = "0007_doc_chunks_embedding_model"
down_revision = "0006_task_costs_ref_unique"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE doc_chunks
        ADD COLUMN IF NOT EXISTS embedding_model text
        """
    )
    op.execute(
        """
        UPDATE doc_chunks
        SET embedding_model = 'nomic-embed-text'
        WHERE embedding_model IS NULL AND embedding IS NOT NULL
        """
    )
    op.execute(
        """
        INSERT INTO cost_rates (cost_type, unit_cost_inr, effective_from) VALUES
          ('embedding_tokens:ollama:nomic-embed-text', 0.0000, '2026-01-01'),
          ('embedding_tokens:gemini:text-embedding-004', 0.0002, '2026-01-01'),
          ('chat_tokens:ollama:llama3.2', 0.0000, '2026-01-01'),
          ('chat_tokens:gemini:gemini-2.0-flash', 0.0003, '2026-01-01')
        ON CONFLICT (cost_type, effective_from) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE doc_chunks DROP COLUMN IF EXISTS embedding_model")