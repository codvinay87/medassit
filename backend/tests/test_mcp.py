from __future__ import annotations

import os
import sys
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from app.mcp.tool_impl import create_automation_ticket_impl, get_task_cost_impl
from app.shared.mcp_session import get_mcp_database_url


@pytest.fixture
def mcp_url():
    url = os.environ.get("MCP_DATABASE_URL")
    if not url:
        base = os.environ.get(
            "DATABASE_URL",
            "postgresql+psycopg://medassist:medassist@localhost:5433/medassist",
        )
        pwd = os.environ.get("MCP_USER_PASSWORD", "mcp-demo-password")
        url = base.replace("medassist:medassist@", f"mcp_user:{pwd}@")
    os.environ["MCP_DATABASE_URL"] = url
    get_mcp_database_url.cache_clear()
    return url


@pytest.fixture
def admin_url():
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+psycopg://medassist:medassist@localhost:5433/medassist",
    )


def test_settings_has_no_supabase_import_url():
    import app.config as config_mod

    fields = config_mod.Settings.model_fields
    assert "supabase_import_db_url" not in fields
    assert "SUPABASE_IMPORT_DB_URL" not in str(fields)


def test_importing_shared_does_not_load_fastapi_app():
    for name in list(sys.modules):
        if name in ("app.main", "app.config") or name.startswith("fastapi"):
            del sys.modules[name]
    import app.shared.mcp_logging  # noqa: F401
    import app.shared.mcp_session  # noqa: F401

    assert "app.main" not in sys.modules


def test_mcp_user_cannot_update_or_delete_tickets(mcp_url):
    engine = create_engine(mcp_url)
    with engine.connect() as conn:
        with pytest.raises(Exception) as exc:
            conn.execute(text("UPDATE tickets SET priority = 'LOW' WHERE ticket_no LIKE 'TKT-%'"))
        assert "permission denied" in str(exc.value).lower() or "insufficient privilege" in str(
            exc.value
        ).lower()
        conn.rollback()
        with pytest.raises(Exception) as exc2:
            conn.execute(text("DELETE FROM tickets WHERE ticket_no LIKE 'TKT-%'"))
        assert "permission denied" in str(exc2.value).lower() or "insufficient privilege" in str(
            exc2.value
        ).lower()
        conn.rollback()


def test_get_task_cost_exact_total(mcp_url):
    admin = create_engine(
        os.environ.get(
            "DATABASE_URL",
            "postgresql+psycopg://medassist:medassist@localhost:5433/medassist",
        )
    )
    ticket_no = None
    with admin.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT ticket_no, id FROM tickets
                WHERE ticket_no ~ '^TKT-[0-9]{6}$'
                ORDER BY opened_at DESC LIMIT 1
                """
            )
        ).fetchone()
        if row is None:
            ticket_no = conn.execute(
                text("SELECT 'TKT-' || to_char(nextval('ticket_no_seq'), 'FM000000')")
            ).scalar_one()
            tid = conn.execute(
                text(
                    """
                    INSERT INTO tickets (ticket_no, order_id, type, status, source, opened_at)
                    SELECT :no, o.id, 'CHECKIN', 'OPEN', 'mcp', now()
                    FROM orders o
                    ORDER BY o.placed_at DESC NULLS LAST, o.created_at DESC
                    LIMIT 1
                    RETURNING id
                    """
                ),
                {"no": ticket_no},
            ).scalar_one()
        else:
            ticket_no, tid = row
        conn.execute(text("DELETE FROM task_costs WHERE ticket_id = :tid"), {"tid": tid})
        conn.execute(
            text(
                """
                INSERT INTO task_costs (ticket_id, cost_type, quantity, unit_cost_inr, amount_inr)
                VALUES
                  (:tid, 'whatsapp_message', 2, 0.45, 0.90),
                  (:tid, 'n8n_execution', 1, 0.16, 0.16)
                """
            ),
            {"tid": tid},
        )
        conn.commit()
    out = get_task_cost_impl(ticket_no)
    assert out["ticket_no"] == ticket_no
    assert out["currency"] == "INR"
    assert out["total"] == pytest.approx(1.06)


def test_create_automation_ticket_mcp_user_idempotent(admin_url, mcp_url):
    from tests.seed_fixtures import ensure_order_without_open_checkin_ticket

    admin = create_engine(admin_url)
    idem = f"pytest-mcp-{uuid4().hex}"
    with admin.connect() as conn:
        from sqlalchemy.orm import Session

        order_no = ensure_order_without_open_checkin_ticket(Session(bind=conn))

    first = create_automation_ticket_impl(
        order_no=order_no,
        ticket_type="CHECKIN",
        reason="pytest mcp automation",
        wait_minutes=30,
        idempotency_key=idem,
    )
    assert first["duplicate"] is False
    assert first.get("ticket_id")
    ticket_no = first["ticket_no"]
    ticket_id = first["ticket_id"]

    engine = create_engine(mcp_url)
    with engine.connect() as conn:
        tid = conn.execute(
            text("SELECT id FROM tickets WHERE ticket_no = :no"),
            {"no": ticket_no},
        ).scalar_one()
        assert str(tid) == ticket_id
        assert conn.execute(
            text("SELECT 1 FROM ticket_events WHERE ticket_id = :tid LIMIT 1"),
            {"tid": tid},
        ).scalar_one()
        ob = conn.execute(
            text(
                """
                SELECT 1 FROM outbox
                WHERE topic = 'checkin.start'
                  AND payload->>'ticket_id' = :tid
                LIMIT 1
                """
            ),
            {"tid": ticket_id},
        ).scalar_one()
        assert ob

    second = create_automation_ticket_impl(
        order_no=order_no,
        ticket_type="CHECKIN",
        reason="pytest mcp automation",
        wait_minutes=30,
        idempotency_key=idem,
    )
    assert second["duplicate"] is True
    assert second["ticket_no"] == ticket_no
    assert second.get("ticket_id") == ticket_id


def test_create_automation_ticket_unknown_order(mcp_url):
    from app.mcp.tool_errors import ToolRejected

    with pytest.raises(ToolRejected) as exc:
        create_automation_ticket_impl(
            order_no="BLK-999999",
            ticket_type="CHECKIN",
            reason="demo",
            idempotency_key=f"test-{uuid4().hex}",
        )
    assert exc.value.status == 404