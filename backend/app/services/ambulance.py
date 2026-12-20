from __future__ import annotations

import json
import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.logging import log_event
from app.domain.geo import haversine_km
from app.jobs import scheduler as job_scheduler
from app.services.ticket_transitions import apply_transition
from app.shared.errors import AppError

logger = logging.getLogger("medassist")
settings = get_settings()


def _ambulance_ref(request_id: UUID) -> str:
    n = int.from_bytes(request_id.bytes[:4], "big") % 100000
    return f"AR-{n}"


def list_free_drivers_by_distance(
    db: Session, *, dest_lat: float, dest_lon: float
) -> list[tuple[UUID, float]]:
    rows = db.execute(
        text(
            """
            SELECT dl.user_id, dl.last_lat, dl.last_lon
            FROM driver_locations dl
            JOIN user_roles ur ON ur.user_id = dl.user_id
            JOIN roles r ON r.id = ur.role_id AND r.code = 'ambulance_driver'
            WHERE dl.last_lat IS NOT NULL AND dl.last_lon IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM ambulance_requests ar
                WHERE ar.driver_id = dl.user_id
                  AND ar.status IN ('REQUESTED','ASSIGNED','EN_ROUTE','ARRIVED')
              )
            """
        )
    ).mappings().all()
    scored: list[tuple[UUID, float]] = []
    for row in rows:
        dist = haversine_km(float(row["last_lat"]), float(row["last_lon"]), dest_lat, dest_lon)
        scored.append((row["user_id"], dist))
    scored.sort(key=lambda item: item[1])
    return scored


def book_ambulance(
    db: Session,
    ticket_id: UUID,
    *,
    agent_id: UUID,
    agent_email: str | None,
    idempotency_key: str,
) -> dict[str, Any]:
    existing = db.execute(
        text(
            """
            SELECT response_body FROM idempotency_keys WHERE key = :k
            """
        ),
        {"k": idempotency_key},
    ).scalar_one_or_none()
    if existing is not None:
        body = existing if isinstance(existing, dict) else json.loads(existing)
        return body

    ticket = db.execute(
        text(
            """
            SELECT t.id, t.status, t.ticket_no, o.id AS order_id
            FROM tickets t
            JOIN orders o ON o.id = t.order_id
            WHERE t.id = :id
            FOR UPDATE
            """
        ),
        {"id": ticket_id},
    ).mappings().fetchone()
    if ticket is None:
        raise AppError("TICKET_NOT_FOUND", "Ticket not found", 404)
    if ticket["status"] != "ESCALATED":
        raise AppError("INVALID_TRANSITION", "Ambulance can only be booked on ESCALATED tickets", 409)

    dup_req = db.execute(
        text(
            """
            SELECT id FROM ambulance_requests
            WHERE idempotency_key = :k
            """
        ),
        {"k": idempotency_key},
    ).scalar_one_or_none()
    if dup_req:
        row = db.execute(
            text("SELECT id, driver_id, status, distance_km FROM ambulance_requests WHERE id = :id"),
            {"id": dup_req},
        ).mappings().fetchone()
        response = _book_response(row, ticket_id=ticket_id)
        db.execute(
            text(
                """
                INSERT INTO idempotency_keys (key, response_body)
                VALUES (:k, CAST(:body AS jsonb))
                ON CONFLICT (key) DO NOTHING
                """
            ),
            {"k": idempotency_key, "body": json.dumps(response)},
        )
        return response

    loc = db.execute(
        text(
            """
            SELECT addr.lat, addr.lon, addr.area_id
            FROM orders o
            JOIN addresses addr ON addr.id = o.address_id
            WHERE o.id = :oid
            """
        ),
        {"oid": ticket["order_id"]},
    ).mappings().fetchone()
    if loc is None or loc["lat"] is None or loc["lon"] is None:
        raise AppError("VALIDATION_ERROR", "Order delivery location missing", 422)

    candidates = list_free_drivers_by_distance(db, dest_lat=float(loc["lat"]), dest_lon=float(loc["lon"]))
    if not candidates:
        raise AppError("NO_FREE_DRIVER", "No free ambulance driver available", 409)

    request_id: UUID | None = None
    driver_id: UUID | None = None
    distance_km: float | None = None
    for did, dist in candidates:
        try:
            with db.begin_nested():
                request_id = db.execute(
                    text(
                        """
                        INSERT INTO ambulance_requests (
                          ticket_id, requested_via, driver_id, status, pickup_area_id,
                          idempotency_key, distance_km, assigned_at
                        ) VALUES (
                          :tid, 'agent', :did, 'ASSIGNED', :area,
                          :idem, :dist, now()
                        )
                        RETURNING id
                        """
                    ),
                    {
                        "tid": ticket_id,
                        "did": did,
                        "area": loc["area_id"],
                        "idem": idempotency_key,
                        "dist": round(dist, 2),
                    },
                ).scalar_one()
                driver_id = did
                distance_km = dist
                break
        except IntegrityError:
            continue

    if request_id is None or driver_id is None or distance_km is None:
        raise AppError("NO_FREE_DRIVER", "No free ambulance driver available", 409)

    apply_transition(
        db,
        ticket_id,
        "ambulance_booked",
        actor_type="agent",
        actor_id=agent_id,
        reason="book_ambulance",
    )

    driver_email = db.execute(
        text("SELECT email FROM users WHERE id = :id"),
        {"id": driver_id},
    ).scalar_one()
    ref = _ambulance_ref(request_id)
    log_event(
        logger,
        logging.INFO,
        "AMBULANCE_VERIFIED",
        f"Agent {agent_email or agent_id} verified the need and booked an ambulance for ticket {ticket['ticket_no']}",
        ticket_id=str(ticket_id),
    )
    log_event(
        logger,
        logging.INFO,
        "DRIVER_AUTO_ASSIGNED",
        f"Nearest free driver {driver_email} assigned ({distance_km:.1f} km away) to ambulance request {ref}",
        ticket_id=str(ticket_id),
    )

    response = {
        "ambulance_request_id": str(request_id),
        "ticket_id": str(ticket_id),
        "driver_id": str(driver_id),
        "status": "ASSIGNED",
        "distance_km": round(distance_km, 2),
    }
    db.execute(
        text(
            """
            INSERT INTO idempotency_keys (key, response_body)
            VALUES (:k, CAST(:body AS jsonb))
            """
        ),
        {"k": idempotency_key, "body": json.dumps(response)},
    )
    return response


def _book_response(row, *, ticket_id: UUID | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "ambulance_request_id": str(row["id"]),
        "driver_id": str(row["driver_id"]) if row.get("driver_id") else None,
        "status": row["status"],
        "distance_km": float(row["distance_km"]) if row.get("distance_km") is not None else None,
    }
    if ticket_id is not None:
        out["ticket_id"] = str(ticket_id)
    return out


def recover_stale_en_route_ambulances(db: Session) -> int:
    """On startup: finish simulated arrivals missed while API was down."""
    rows = db.execute(
        text(
            """
            UPDATE ambulance_requests
            SET status = 'ARRIVED', arrived_at = now(), updated_at = now()
            WHERE status = 'EN_ROUTE'
              AND en_route_at IS NOT NULL
              AND en_route_at < now() - (:secs || ' seconds')::interval
            RETURNING id, ticket_id
            """
        ),
        {"secs": settings.ambulance_arrival_sim_seconds},
    ).mappings().all()
    for row in rows:
        ref = _ambulance_ref(row["id"])
        log_event(
            logger,
            logging.INFO,
            "AMBULANCE_ARRIVED",
            f"Ambulance request {ref} marked arrived (simulated)",
            ticket_id=str(row["ticket_id"]),
        )
    return len(rows)


def list_driver_requests(db: Session, driver_id: UUID) -> list[dict[str, Any]]:
    rows = db.execute(
        text(
            """
            SELECT ar.id, ar.ticket_id, ar.status, ar.distance_km,
                   ar.requested_at, ar.en_route_at, ar.arrived_at,
                   t.ticket_no, addr.line1, addr.lat, addr.lon
            FROM ambulance_requests ar
            JOIN tickets t ON t.id = ar.ticket_id
            JOIN orders o ON o.id = t.order_id
            JOIN addresses addr ON addr.id = o.address_id
            WHERE ar.driver_id = :did
            ORDER BY ar.requested_at DESC
            LIMIT 50
            """
        ),
        {"did": driver_id},
    ).mappings().all()
    return [
        {
            "id": str(r["id"]),
            "ticket_id": str(r["ticket_id"]),
            "ticket_no": r["ticket_no"],
            "status": r["status"],
            "distance_km": float(r["distance_km"]) if r["distance_km"] is not None else None,
            "delivery_address": r["line1"],
            "delivery_lat": float(r["lat"]) if r["lat"] is not None else None,
            "delivery_lon": float(r["lon"]) if r["lon"] is not None else None,
            "requested_at": r["requested_at"].isoformat() if r["requested_at"] else None,
            "en_route_at": r["en_route_at"].isoformat() if r["en_route_at"] else None,
            "arrived_at": r["arrived_at"].isoformat() if r["arrived_at"] else None,
        }
        for r in rows
    ]


def mark_ambulance_arrived(request_id: UUID) -> None:
    from app.db import SessionLocal

    db = SessionLocal()
    try:
        row = db.execute(
            text(
                """
                SELECT ar.id, ar.ticket_id, ar.status
                FROM ambulance_requests ar
                WHERE ar.id = :id
                FOR UPDATE OF ar
                """
            ),
            {"id": request_id},
        ).mappings().fetchone()
        if row is None or row["status"] != "EN_ROUTE":
            db.rollback()
            return
        db.execute(
            text(
                """
                UPDATE ambulance_requests
                SET status = 'ARRIVED', arrived_at = now(), updated_at = now()
                WHERE id = :id AND status = 'EN_ROUTE'
                """
            ),
            {"id": request_id},
        )
        db.commit()
        ref = _ambulance_ref(request_id)
        log_event(
            logger,
            logging.INFO,
            "AMBULANCE_ARRIVED",
            f"Ambulance request {ref} marked arrived (simulated)",
            ticket_id=str(row["ticket_id"]),
        )
    finally:
        db.close()


def update_request_status(
    db: Session,
    request_id: UUID,
    driver_id: UUID,
    *,
    new_status: str,
) -> dict[str, Any]:
    if new_status not in ("en_route", "handed_over", "cancelled"):
        raise AppError("VALIDATION_ERROR", "status must be en_route, handed_over, or cancelled", 422)
    if new_status == "arrived":
        raise AppError("VALIDATION_ERROR", "ARRIVED is set by the backend timer", 422)

    row = db.execute(
        text(
            """
            SELECT ar.id, ar.ticket_id, ar.status, ar.driver_id
            FROM ambulance_requests ar
            WHERE ar.id = :id
            FOR UPDATE OF ar
            """
        ),
        {"id": request_id},
    ).mappings().fetchone()
    if row is None:
        raise AppError("AMBULANCE_REQUEST_NOT_FOUND", "Ambulance request not found", 404)
    if row["driver_id"] != driver_id:
        raise AppError("FORBIDDEN", "Not assigned to this request", 403)

    driver_email = db.execute(
        text("SELECT email FROM users WHERE id = :id"),
        {"id": driver_id},
    ).scalar_one()
    ref = _ambulance_ref(request_id)

    if new_status == "en_route":
        if row["status"] not in ("ASSIGNED", "REQUESTED"):
            raise AppError("INVALID_TRANSITION", f"Cannot start en_route from {row['status']}", 409)
        db.execute(
            text(
                """
                UPDATE ambulance_requests
                SET status = 'EN_ROUTE', en_route_at = now(), updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": request_id},
        )
        job_scheduler.schedule_ambulance_arrival(request_id, settings.ambulance_arrival_sim_seconds)
        log_event(
            logger,
            logging.INFO,
            "AMBULANCE_EN_ROUTE",
            f"Driver {driver_email} pressed Start session; arrival simulated in "
            f"{settings.ambulance_arrival_sim_seconds} s",
            ticket_id=str(row["ticket_id"]),
        )
        return {"status": "EN_ROUTE"}

    if new_status == "handed_over":
        if row["status"] != "ARRIVED":
            raise AppError("INVALID_TRANSITION", "handed_over requires ARRIVED", 409)
        db.execute(
            text(
                """
                UPDATE ambulance_requests
                SET status = 'HANDED_OVER', completed_at = now(), updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": request_id},
        )
        apply_transition(
            db,
            row["ticket_id"],
            "ambulance_completed",
            actor_type="agent",
            actor_id=driver_id,
            reason="handed_over",
        )
        log_event(
            logger,
            logging.INFO,
            "AMBULANCE_HANDED_OVER",
            f"Driver {driver_email} marked request {ref} handed over; ticket marked AMBULANCE_COMPLETED",
            ticket_id=str(row["ticket_id"]),
        )
        return {"status": "HANDED_OVER", "ticket_status": "AMBULANCE_COMPLETED"}

    if new_status == "cancelled":
        if row["status"] in ("HANDED_OVER", "CANCELLED"):
            raise AppError("INVALID_TRANSITION", "Request already finished", 409)
        db.execute(
            text(
                """
                UPDATE ambulance_requests
                SET status = 'CANCELLED', completed_at = now(), updated_at = now()
                WHERE id = :id
                """
            ),
            {"id": request_id},
        )
        return {"status": "CANCELLED"}

    raise AppError("VALIDATION_ERROR", "Unknown status", 422)