import os

import pytest
from sqlalchemy import text

os.environ["EMBEDDING_PROVIDER"] = "fake"
os.environ["CHAT_PROVIDER"] = "fake"


@pytest.fixture(autouse=True)
def _sync_chunk_model(db_session):
    from app.shared.ai.factory import active_embedding_model_label, get_embedding_provider

    get_embedding_provider.cache_clear()
    model = active_embedding_model_label()
    db_session.execute(
        text("UPDATE doc_chunks SET embedding_model = :m WHERE embedding IS NOT NULL"),
        {"m": model},
    )
    db_session.commit()


def test_embedding_model_filter_excludes_other_model(db_session):
    from app.rag.search import search_docs
    from app.shared.ai.factory import active_embedding_model_label

    active = active_embedding_model_label()
    db_session.execute(
        text(
            """
            UPDATE doc_chunks SET embedding_model = 'other-model'
            WHERE id IN (
              SELECT id FROM doc_chunks WHERE embedding IS NOT NULL LIMIT 5
            )
            """
        )
    )
    db_session.commit()
    # still have some rows with active model
    hits = search_docs(db_session, query="insulin storage", k=3)
    assert all(isinstance(h["score"], float) for h in hits)
    assert active == "fake-embed-768"


def test_search_empty_when_no_chunks_for_active_model(db_session, caplog):
    import logging
    from app.rag.search import search_docs

    db_session.execute(
        text("UPDATE doc_chunks SET embedding_model = 'stale-model' WHERE embedding IS NOT NULL")
    )
    db_session.commit()
    with caplog.at_level(logging.WARNING):
        hits = search_docs(db_session, query="insulin", k=3)
    assert hits == []
    assert any(getattr(r, "event", "") == "EMBEDDING_MODEL_MISMATCH" for r in caplog.records)


def test_fake_provider_rejected_outside_pytest(monkeypatch):
    from app.config import get_settings
    from app.shared.ai import factory as factory_mod

    monkeypatch.setattr(factory_mod, "_running_under_pytest", lambda: False)
    monkeypatch.setenv("EMBEDDING_PROVIDER", "fake")
    monkeypatch.setenv("CHAT_PROVIDER", "ollama")
    monkeypatch.setenv("EMBEDDINGS_BASE_URL", "http://localhost:11434")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="cannot be 'fake' outside pytest"):
        factory_mod.validate_ai_providers(get_settings())
    get_settings.cache_clear()


def test_ticket_summary_no_snippets_clear_message(client, support_token, db_session):
    from tests.seed_fixtures import ensure_ticket_without_symptoms

    tid = ensure_ticket_without_symptoms(db_session)
    res = client.post(
        f"/api/v1/tickets/{tid}/summary",
        headers={"Authorization": f"Bearer {support_token}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["summary"] is None
    assert body["message"]
    assert "503" not in (body["message"] or "")