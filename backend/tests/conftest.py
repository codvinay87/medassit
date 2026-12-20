from __future__ import annotations

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

_test_db = os.environ.get("TEST_DATABASE_URL", "").strip()
if _test_db:
    os.environ["DATABASE_URL"] = _test_db
else:
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql+psycopg://medassist:medassist@localhost:5433/medassist_test",
    )

os.environ.setdefault("JWT_SECRET", "test-jwt-secret-for-pytest-only")
os.environ["DISABLE_SCHEDULER"] = "1"
# Always use fake AI in pytest (override developer .env gemini/ollama).
os.environ["EMBEDDING_PROVIDER"] = "fake"
os.environ["CHAT_PROVIDER"] = "fake"
os.environ["EMBEDDINGS_PROVIDER"] = "fake"

from app.config import get_settings  # noqa: E402
from app.shared.ai.factory import get_embedding_provider  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()
get_embedding_provider.cache_clear()


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def support_token(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "support@demo", "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password")},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


@pytest.fixture
def db_session():
    from sqlalchemy.orm import Session
    from app.db import SessionLocal

    s: Session = SessionLocal()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def rider_token(client: TestClient) -> str:
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "rider1@demo", "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password")},
    )
    assert res.status_code == 200, res.text
    return res.json()["access_token"]