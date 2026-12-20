import os

import pytest
from sqlalchemy import text
from uuid import uuid4

os.environ["EMBEDDINGS_PROVIDER"] = "fake"


@pytest.fixture(scope="module", autouse=True)
def _ensure_ingested():
    from app.db import SessionLocal
    from app.rag.ingest import ingest_corpus
    from app.shared.ai.factory import active_embedding_model_label, get_embedding_provider
    from sqlalchemy import text

    get_embedding_provider.cache_clear()
    db = SessionLocal()
    try:
        ingest_corpus(db)
        model = active_embedding_model_label()
        db.execute(
            text("UPDATE doc_chunks SET embedding_model = :m WHERE embedding IS NOT NULL"),
            {"m": model},
        )
        db.commit()
    finally:
        db.close()


def test_ingest_idempotent():
    from app.db import SessionLocal
    from app.rag.ingest import ingest_corpus

    db = SessionLocal()
    try:
        stats = ingest_corpus(db)
        assert stats["inserted_chunks"] == 0
        assert stats["skipped_sources"] >= 10
    finally:
        db.close()


def test_call_script_pointers(client, support_token, db_session):
    from tests.seed_fixtures import ensure_life_saving_order_id

    order_id = ensure_life_saving_order_id(db_session)
    res = client.get(
        f"/api/v1/orders/{order_id}/call-script",
        headers={"Authorization": f"Bearer {support_token}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["general_steps"]) >= 4
    assert data["disclaimer"]
    life = [m for m in data["medicines"] if m["pointers"]]
    assert life
    ls_med = db_session.execute(
        text(
            """
            SELECT m.id FROM medicines m
            JOIN order_items oi ON oi.medicine_id = m.id
            WHERE oi.order_id = :oid AND m.is_life_saving = true
            """
        ),
        {"oid": order_id},
    ).fetchall()
    ls_ids = {str(r[0]) for r in ls_med}
    for med in data["medicines"]:
        if med["medicine_id"] in ls_ids:
            assert len(med["pointers"]) >= 3, med
        for p in med["pointers"]:
            assert p["url"] and p["source_title"] and p["text"]


def test_search_insulin_storage(client, support_token):
    res = client.get(
        "/api/v1/search-docs",
        params={"q": "insulin storage refrigerate"},
        headers={"Authorization": f"Bearer {support_token}"},
    )
    assert res.status_code == 200
    items = res.json()["items"]
    assert items
    assert any(
        "INS-GLA" in (i.get("medicine_sku") or "")
        or "refrigerat" in i["text"].lower()
        or "storage" in i["text"].lower()
        for i in items
    )


def test_symptom_logged(client, support_token, db_session, caplog):
    import logging

    ticket_id = _seed_ticket(db_session)
    with caplog.at_level(logging.INFO, logger="medassist"):
        res = client.post(
            f"/api/v1/tickets/{ticket_id}/symptoms",
            json={"text": "feeling faint", "severity": "mild"},
            headers={"Authorization": f"Bearer {support_token}"},
        )
    assert res.status_code == 200
    assert any(getattr(r, "event", "") == "SYMPTOM_LOGGED" for r in caplog.records)


def test_embeddings_unavailable(monkeypatch, caplog):
    import logging

    from app.rag.embeddings import EmbeddingsUnavailable, embed_texts
    from app.shared.ai.base import AIProviderError

    class BoomProvider:
        provider_name = "ollama"
        model_name = "x"
        rate_cost_type = "embedding_tokens:ollama:x"

        def embed(self, texts):
            raise AIProviderError("Ollama not reachable")

    monkeypatch.setattr(
        "app.services.ai_usage.get_embedding_provider",
        lambda: BoomProvider(),
    )
    with caplog.at_level(logging.ERROR, logger="medassist"):
        with pytest.raises(EmbeddingsUnavailable):
            embed_texts(["hypoglycaemia"])
    assert any(getattr(r, "event", "") == "EMBEDDINGS_UNAVAILABLE" for r in caplog.records)


def test_symptom_stream_snippets_only(client, support_token, db_session, caplog):
    import logging
    ticket_id = _seed_ticket(db_session)
    with caplog.at_level(logging.INFO, logger="medassist"):
        res = client.post(
            f"/api/v1/tickets/{ticket_id}/symptoms/stream",
            json={"text": "dizzy and sweaty hypoglycaemia", "severity": "moderate"},
            headers={"Authorization": f"Bearer {support_token}"},
        )
    assert res.status_code == 200
    body = res.text
    assert "event: match" in body or "event: done" in body
    assert "source_title" in body or "count" in body
    events = {getattr(r, "event", "") for r in caplog.records}
    assert "SYMPTOM_STREAM_STARTED" in events
    assert "SYMPTOM_STREAM_DONE" in events


@pytest.fixture
def db_session():
    from app.db import SessionLocal

    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


def _seed_ticket(db):
    existing = db.execute(
        text("SELECT id FROM tickets WHERE status NOT IN ('CLOSED', 'CANCELLED') LIMIT 1")
    ).scalar_one_or_none()
    if existing:
        return existing
    order_id = db.execute(text("SELECT id FROM orders LIMIT 1")).scalar_one_or_none()
    if order_id is None:
        pytest.skip("no orders")
    tid = uuid4()
    tno = f"TKT-{tid.hex[:6].upper()}"
    db.execute(
        text(
            """
            INSERT INTO tickets (id, ticket_no, order_id, type, status)
            VALUES (:id, :no, :oid, 'CALLBACK', 'OPEN')
            """
        ),
        {"id": tid, "no": tno, "oid": order_id},
    )
    db.commit()
    return tid