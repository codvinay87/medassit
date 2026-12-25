from __future__ import annotations

import hashlib
import re
from pathlib import Path

import yaml
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.rag.chunker import chunk_markdown
from app.services.ai_usage import embed_texts_logged
from app.shared.ai.factory import active_embedding_model_label

_FRONT_MATTER = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)
ROOT = Path(__file__).resolve().parents[3]
CORPUS_DIR = ROOT / "scripts" / "docs_corpus"


def _parse_md(path: Path) -> tuple[dict, str]:
    raw = path.read_text(encoding="utf-8")
    meta: dict = {}
    body = raw
    m = _FRONT_MATTER.match(raw)
    if m:
        meta = yaml.safe_load(m.group(1)) or {}
        body = raw[m.end() :]
    return meta, body


def ingest_corpus(db: Session, corpus_dir: Path | None = None) -> dict[str, int]:
    corpus_dir = corpus_dir or CORPUS_DIR
    inserted_chunks = 0
    skipped_sources = 0
    for path in sorted(corpus_dir.glob("*.md")):
        meta, body = _parse_md(path)
        content_hash = hashlib.sha256(body.encode()).hexdigest()
        existing = db.execute(
            text("SELECT id FROM doc_sources WHERE content_hash = :h"),
            {"h": content_hash},
        ).scalar_one_or_none()
        if existing:
            skipped_sources += 1
            continue

        medicine_id = None
        sku = meta.get("medicine_sku")
        if sku:
            medicine_id = db.execute(
                text("SELECT id FROM medicines WHERE sku = :sku"),
                {"sku": sku},
            ).scalar_one_or_none()

        source_id = db.execute(
            text(
                """
                INSERT INTO doc_sources (title, url, licence, medicine_id, content_hash, ingested_at)
                VALUES (:title, :url, :licence, :mid, :hash, now())
                RETURNING id
                """
            ),
            {
                "title": meta.get("title", path.stem),
                "url": meta.get("url", ""),
                "licence": meta.get("licence", "public-domain-demo"),
                "mid": medicine_id,
                "hash": content_hash,
            },
        ).scalar_one()

        chunks = chunk_markdown(body)
        if not chunks:
            continue
        texts = [c.content for c in chunks]
        vectors = embed_texts_logged(db, texts, ref_prefix=f"ingest:{source_id}")
        model = active_embedding_model_label()
        for idx, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
            vec_literal = "[" + ",".join(f"{v:.8f}" for v in vector) + "]"
            db.execute(
                text(
                    """
                    INSERT INTO doc_chunks (
                      source_id, chunk_index, section, content, tags, token_count,
                      embedding, embedding_model
                    ) VALUES (
                      :sid, :idx, :section, :content, :tags, :tc,
                      CAST(:vec AS vector), :model
                    )
                    """
                ),
                {
                    "sid": source_id,
                    "idx": idx,
                    "section": chunk.section,
                    "content": chunk.content,
                    "tags": chunk.tags,
                    "tc": chunk.token_count,
                    "vec": vec_literal,
                    "model": model,
                },
            )
            inserted_chunks += 1
    db.commit()
    return {"inserted_chunks": inserted_chunks, "skipped_sources": skipped_sources}


def main() -> None:
    db = SessionLocal()
    try:
        stats = ingest_corpus(db)
        print(f"ingest complete: {stats}")
    finally:
        db.close()


if __name__ == "__main__":
    main()