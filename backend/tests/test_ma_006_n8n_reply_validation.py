from __future__ import annotations

import logging
import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.main import app

URL = "/webhooks/n8n/reply"
TOKEN = os.environ.get("INTERNAL_TOKEN", "local-dev-internal-token-change-me")
HEADERS = {"X-Internal-Token": TOKEN}

c = TestClient(app, raise_server_exceptions=False)


def _count(db_session, where: str, params: dict) -> int:
    return db_session.execute(text(f"SELECT count(*) FROM messages WHERE {where}"), params).scalar_one()


def _assert_422(res, field: str | None):
    assert res.status_code == 422, res.text
    err = res.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert err["request_id"]
    if field:
        assert field in err["message"]
    assert "KeyError" not in res.text and "Traceback" not in res.text


def test_ma_006_missing_provider_message_id_is_422(db_session):
    before = _count(db_session, "true", {})
    res = c.post(URL, json={"channel": "telegram", "text": "ma006-missing-pmid"}, headers=HEADERS)
    _assert_422(res, "provider_message_id")
    db_session.rollback()
    assert _count(db_session, "true", {}) == before


@pytest.mark.parametrize("value", ["", "   ", 123, None, ["x"]])
def test_ma_006_bad_provider_message_id_values_are_422(value):
    res = c.post(
        URL,
        json={"channel": "telegram", "text": "hello", "provider_message_id": value},
        headers=HEADERS,
    )
    _assert_422(res, "provider_message_id")


@pytest.mark.parametrize(
    "payload,field",
    [
        ({"text": "hi", "provider_message_id": "ma006-x"}, "channel"),
        ({"channel": "telegram", "provider_message_id": "ma006-x"}, "text"),
        ({"channel": "telegram", "text": 5, "provider_message_id": "ma006-x"}, "text"),
        ([1, 2], "Request body must be a JSON object"),
    ],
)
def test_ma_006_missing_channel_or_text_is_422(payload, field):
    res = c.post(URL, json=payload, headers=HEADERS)
    _assert_422(res, field)


@pytest.mark.parametrize("channel", ["sms", ""])
def test_ma_006_invalid_channel_is_422(channel, db_session):
    pmid = f"ma006-{uuid.uuid4()}"
    res = c.post(
        URL, json={"channel": channel, "text": "hello", "provider_message_id": pmid}, headers=HEADERS
    )
    _assert_422(res, "channel")
    for name in ("whatsapp", "telegram", "email", "web"):
        assert name in res.json()["error"]["message"]
    assert _count(db_session, "provider_message_id = :p", {"p": pmid}) == 0


def test_ma_006_auth_checked_before_validation():
    bad = {"channel": "telegram", "text": "hello"}
    for headers in ({}, {"X-Internal-Token": "wrong-token"}):
        res = c.post(URL, json=bad, headers=headers)
        assert res.status_code == 401, res.text
        assert res.json()["error"]["code"] == "WEBHOOK_REJECTED"


def test_ma_006_rejection_is_logged_in_plain_english(caplog):
    with caplog.at_level(logging.INFO, logger="medassist"):
        res = c.post(URL, json={"channel": "telegram", "text": "hello"}, headers=HEADERS)
    assert res.status_code == 422
    hits = [r for r in caplog.records if getattr(r, "event", "") == "N8N_REPLY_REJECTED"]
    assert hits
    assert hits[0].levelno == logging.WARNING
    assert "provider_message_id is missing" in hits[0].getMessage()
    assert hits[0].getMessage().startswith("Reply from n8n rejected")
    assert all(TOKEN not in r.getMessage() and TOKEN not in str(r.__dict__) for r in caplog.records)


def test_ma_006_valid_reply_still_ok_and_idempotent(db_session):
    pmid = f"ma006-{uuid.uuid4()}"
    payload = {"channel": "telegram", "text": "hello", "provider_message_id": pmid}
    r1 = c.post(URL, json=payload, headers=HEADERS)
    r2 = c.post(URL, json=payload, headers=HEADERS)
    assert r1.status_code == 200, r1.text
    assert r2.status_code == 200, r2.text
    assert r1.json()["action"] == "UNMATCHED"
    assert r2.json() == r1.json()
    db_session.rollback()
    assert _count(db_session, "provider_message_id = :p", {"p": pmid}) == 1
