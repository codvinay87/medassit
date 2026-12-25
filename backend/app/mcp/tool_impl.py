"""MCP tool bodies — DB via MCP_DATABASE_URL only."""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import text

from app.mcp.tool_errors import ToolRejected
from app.rag.search import search_docs
from app.services.automation_tickets import create_automation_ticket
from app.shared.errors import AppError
from app.shared.mcp_session import mcp_session

IST = ZoneInfo("Asia/Kolkata")
_TICKET_NO = re.compile(r"^TKT-\d{6}$")


def list_tasks_impl(
    *,
    date: str | None = None,
    status: list[str] | None = None,
    assigned_to: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    limit = min(max(limit, 1), 100)
    db = mcp_session()
    try:
        clauses = ["1=1"]
        params: dict[str, Any] = {"lim": limit}
        if date:
            day = datetime.fromisoformat(date).date()
        else:
            day = datetime.now(IST).date()
        start = datetime.combine(day, datetime.min.time(), tzinfo=IST).astimezone(UTC)
        end = start + timedelta(days=1)
        params["start"] = start
        params["end"] = end
        clauses.append("t.opened_at >= :start AND t.opened_at < :end")

        if status:
            clauses.append("t.status = ANY(:statuses)")
            params["statuses"] = status

        if assigned_to:
            if assigned_to == "me":
                raise ToolRejected("assigned_to 'me' requires an agent context", 422)
            agent_id = db.execute(
                text("SELECT id FROM users WHERE email = :e"),
                {"e": assigned_to},
            ).scalar_one_or_none()
            if agent_id is None:
                raise ToolRejected(f"unknown agent email {assigned_to}", 404)
            clauses.append("t.assigned_agent_id = :aid")
            params["aid"] = agent_id

        where = " AND ".join(clauses)
        rows = db.execute(
            text(
                f"""
                SELECT
                  t.ticket_no, t.type, t.status, t.priority,
                  o.external_order_id AS order_no,
                  ar.name AS area,
                  c.scheduled_for AS due_at,
                  ua.email AS assigned_to
                FROM tickets t
                JOIN orders o ON o.id = t.order_id
                JOIN addresses ad ON ad.id = o.address_id
                JOIN areas ar ON ar.id = ad.area_id
                LEFT JOIN users ua ON ua.id = t.assigned_agent_id
                LEFT JOIN LATERAL (
                  SELECT scheduled_for FROM checkins
                  WHERE ticket_id = t.id
                  ORDER BY created_at DESC LIMIT 1
                ) c ON true
                WHERE {where}
                ORDER BY t.priority DESC, t.opened_at DESC
                LIMIT :lim
                """
            ),
            params,
        ).mappings().all()
        tasks = [
            {
                "ticket_no": r["ticket_no"],
                "type": r["type"],
                "status": r["status"],
                "priority": r["priority"],
                "order_no": r["order_no"],
                "area": r["area"],
                "due_at": r["due_at"].isoformat() if r["due_at"] else None,
                "assigned_to": r["assigned_to"],
            }
            for r in rows
        ]
        return {"tasks": tasks, "count": len(tasks)}
    finally:
        db.close()


def get_task_cost_impl(ticket_no: str) -> dict[str, Any]:
    if not _TICKET_NO.match(ticket_no):
        raise ToolRejected("ticket_no must match TKT-000000", 422)
    db = mcp_session()
    try:
        tid = db.execute(
            text("SELECT id FROM tickets WHERE ticket_no = :no"),
            {"no": ticket_no},
        ).scalar_one_or_none()
        if tid is None:
            raise ToolRejected(f"unknown ticket {ticket_no}", 404)
        rows = db.execute(
            text(
                """
                SELECT cost_type,
                       SUM(quantity)::float AS count,
                       SUM(amount_inr)::float AS amount
                FROM task_costs
                WHERE ticket_id = :tid
                GROUP BY cost_type
                ORDER BY cost_type
                """
            ),
            {"tid": tid},
        ).mappings().all()
        breakdown = [
            {"cost_type": r["cost_type"], "count": r["count"], "amount": r["amount"]}
            for r in rows
        ]
        total = round(sum(b["amount"] for b in breakdown), 2)
        return {
            "ticket_no": ticket_no,
            "currency": "INR",
            "total": total,
            "breakdown": breakdown,
        }
    finally:
        db.close()


def create_automation_ticket_impl(
    *,
    order_no: str,
    ticket_type: str,
    reason: str,
    wait_minutes: int = 30,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    db = mcp_session()
    try:
        try:
            result = create_automation_ticket(
                db,
                order_no=order_no,
                ticket_type=ticket_type,
                reason=reason,
                wait_minutes=wait_minutes,
                idempotency_key=idempotency_key,
            )
            db.commit()
            return result
        except AppError as exc:
            db.rollback()
            raise ToolRejected(exc.message, exc.status_code, code=exc.code) from exc
    finally:
        db.close()


def search_docs_impl(
    *,
    query: str,
    medicine: str | None = None,
    k: int = 5,
) -> dict[str, Any]:
    if len(query.strip()) < 2:
        raise ToolRejected("query min length 2", 422)
    k = min(max(k, 1), 10)
    db = mcp_session()
    try:
        medicine_id = None
        if medicine:
            medicine_id = db.execute(
                text(
                    """
                    SELECT id FROM medicines
                    WHERE sku = :m OR lower(name) = lower(:m)
                    LIMIT 1
                    """
                ),
                {"m": medicine},
            ).scalar_one_or_none()
            if medicine_id is None:
                raise ToolRejected(f"unknown medicine {medicine}", 404)
        matches = search_docs(db, query=query, medicine_id=medicine_id, k=k)
        results = [
            {
                "text": m["text"][:500],
                "source_title": m["source_title"],
                "section": m.get("section"),
                "url": m["url"],
                "score": round(float(m["score"]), 4),
            }
            for m in matches
        ]
        return {
            "results": results,
            "disclaimer": "Demo only, not medical advice",
        }
    finally:
        db.close()