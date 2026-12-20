import logging

from app.core.logging import (
    MedAssistLogFilter,
    TextFormatter,
    configure_logging,
    get_logger,
    log_event,
)


def test_caplog_authenticated_log_line_includes_req_id(client, support_token, caplog):
    """Authenticated handler logs must format as req=<X-Request-ID> (see TextFormatter)."""
    from sqlalchemy import text

    from app.db import SessionLocal

    from tests.seed_fixtures import ensure_open_ticket_id

    db = SessionLocal()
    try:
        ticket_id = ensure_open_ticket_id(db)
    finally:
        db.close()

    rid = "caplog-req-abc12"
    formatter = TextFormatter()
    log_filter = MedAssistLogFilter()
    caplog.handler.addFilter(log_filter)
    with caplog.at_level(logging.INFO, logger="medassist"):
        res = client.post(
            f"/api/v1/tickets/{ticket_id}/symptoms",
            json={"text": "test symptom for req id logging", "severity": "mild"},
            headers={
                "Authorization": f"Bearer {support_token}",
                "X-Request-ID": rid,
            },
        )
    assert res.status_code == 200
    assert res.headers.get("X-Request-ID") == rid
    symptom_logs = [r for r in caplog.records if getattr(r, "event", None) == "SYMPTOM_LOGGED"]
    assert symptom_logs, "expected SYMPTOM_LOGGED during authenticated POST"
    for record in symptom_logs:
        assert record.request_id == rid, getattr(record, "request_id", None)
        line = formatter.format(record)
        assert f"req={rid}" in line, line


def test_log_event_format_text(caplog):
    configure_logging()
    logger = get_logger()
    with caplog.at_level(logging.INFO):
        log_event(logger, logging.INFO, "SAMPLE_EVENT", "Sample message for caplog test")
    assert any(getattr(r, "event", None) == "SAMPLE_EVENT" for r in caplog.records)