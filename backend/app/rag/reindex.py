"""Re-embed all doc_chunks with the active embedding provider."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.services.ai_usage import embed_texts_logged
from app.shared.ai.factory import active_embedding_model_label


def reindex_all_chunks(db: Session) -> dict[str, int]:
    model = active_embedding_model_label()
    rows = db.execute(
        text("SELECT id, content FROM doc_chunks ORDER BY source_id, chunk_index")
    ).mappings().all()
    updated = 0
    batch_size = 16
    for i in range(0, len(rows), batch_size):
        batch = rows[i : i + batch_size]
        texts = [r["content"] for r in batch]
        vectors = embed_texts_logged(db, texts, ref_prefix="reindex")
        for row, vector in zip(batch, vectors, strict=True):
            vec_literal = "[" + ",".join(f"{v:.8f}" for v in vector) + "]"
            db.execute(
                text(
                    """
                    UPDATE doc_chunks
                    SET embedding = CAST(:vec AS vector),
                        embedding_model = :model,
                        updated_at = now()
                    WHERE id = :id
                    """
                ),
                {"vec": vec_literal, "model": model, "id": row["id"]},
            )
            updated += 1
    db.commit()
    return {"updated_chunks": updated, "embedding_model": model}


def main() -> None:
    db = SessionLocal()
    try:
        stats = reindex_all_chunks(db)
        print(f"reindex complete: {stats}")
    finally:
        db.close()


if __name__ == "__main__":
    main()