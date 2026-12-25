from __future__ import annotations

import asyncio
import json
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import AsyncIterator

import psycopg
from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal
from app.shared.deps import require_roles

router = APIRouter(tags=["stream"])
settings = get_settings()


def _dsn() -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://")


def _load_event(event_id: int) -> dict | None:
    db = SessionLocal()
    try:
        row = db.execute(
            text(
                """
                SELECT id, event_type, payload, created_at
                FROM dashboard_events WHERE id = :id
                """
            ),
            {"id": event_id},
        ).mappings().fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "event_type": row["event_type"],
            "payload": row["payload"],
            "created_at": row["created_at"].isoformat(),
        }
    finally:
        db.close()


def _replay_since(last_id: int, since: datetime) -> list[dict]:
    db = SessionLocal()
    try:
        rows = db.execute(
            text(
                """
                SELECT id, event_type, payload, created_at
                FROM dashboard_events
                WHERE id > :last_id AND created_at >= :since
                ORDER BY id ASC
                """
            ),
            {"last_id": last_id, "since": since},
        ).mappings().all()
        return [
            {
                "id": row["id"],
                "event_type": row["event_type"],
                "payload": row["payload"],
                "created_at": row["created_at"].isoformat(),
            }
            for row in rows
        ]
    finally:
        db.close()


async def _sse_generator(
    request: Request,
    last_event_id: str | None,
) -> AsyncIterator[bytes]:
    since = datetime.now(UTC) - timedelta(minutes=10)
    last_id = int(last_event_id) if last_event_id and last_event_id.isdigit() else 0

    yield b": stream-open\n\n"

    for evt in _replay_since(last_id, since):
        if await request.is_disconnected():
            return
        data = json.dumps(evt, default=str)
        yield f"id: {evt['id']}\nevent: {evt['event_type']}\ndata: {data}\n\n".encode()

    queue: asyncio.Queue[int] = asyncio.Queue()
    loop = asyncio.get_running_loop()
    stop = threading.Event()

    def worker_fn() -> None:
        with psycopg.connect(_dsn(), autocommit=True) as conn:
            conn.execute("LISTEN dashboard_events")
            while not stop.is_set():
                for notify in conn.notifies(timeout=1.0):
                    if stop.is_set():
                        return
                    if notify.payload and notify.payload.isdigit():
                        try:
                            loop.call_soon_threadsafe(queue.put_nowait, int(notify.payload))
                        except RuntimeError:
                            return

    thread = threading.Thread(target=worker_fn, daemon=True)
    thread.start()
    keepalive_at = time.monotonic()
    try:
        while True:
            if await request.is_disconnected():
                break
            try:
                event_id = await asyncio.wait_for(queue.get(), timeout=5.0)
            except asyncio.TimeoutError:
                if time.monotonic() - keepalive_at >= 15:
                    yield b": keepalive\n\n"
                    keepalive_at = time.monotonic()
                continue
            evt = _load_event(event_id)
            if evt:
                data = json.dumps(evt, default=str)
                yield f"id: {evt['id']}\nevent: {evt['event_type']}\ndata: {data}\n\n".encode()
                keepalive_at = time.monotonic()
    finally:
        stop.set()
        thread.join(timeout=3.0)


@router.get("/stream/alerts")
async def stream_alerts(
    request: Request,
    last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
    _user=Depends(require_roles("medical_support", "admin")),
):
    return StreamingResponse(
        _sse_generator(request, last_event_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )