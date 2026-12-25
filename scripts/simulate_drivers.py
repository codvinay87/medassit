#!/usr/bin/env python3
"""Nudge demo ambulance drivers' last_lat/last_lon on a timer (PLAN R-149)."""

from __future__ import annotations

import math
import os
import random
import time
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

INTERVAL_SECONDS = float(os.environ.get("DRIVER_SIM_INTERVAL_SECONDS", "15"))
STEP_KM = float(os.environ.get("DRIVER_SIM_STEP_KM", "0.05"))


def _db_url() -> str:
    raw = os.environ.get("DATABASE_URL", "postgresql://medassist:medassist@localhost:5433/medassist")
    return raw.replace("postgresql+psycopg://", "postgresql://")


def _jitter_latlon(lat: float, lon: float) -> tuple[float, float]:
    angle = random.random() * 2 * math.pi
    dlat = (STEP_KM / 111.0) * math.cos(angle)
    dlon = (STEP_KM / (111.0 * math.cos(math.radians(lat)))) * math.sin(angle)
    return round(lat + dlat, 6), round(lon + dlon, 6)


def tick(conn: psycopg.Connection) -> int:
    rows = conn.execute(
        """
        SELECT dl.user_id, dl.last_lat, dl.last_lon
        FROM driver_locations dl
        JOIN user_roles ur ON ur.user_id = dl.user_id
        JOIN roles r ON r.id = ur.role_id AND r.code = 'ambulance_driver'
        """
    ).fetchall()
    updated = 0
    for user_id, lat, lon in rows:
        if lat is None or lon is None:
            continue
        nlat, nlon = _jitter_latlon(float(lat), float(lon))
        conn.execute(
            """
            UPDATE driver_locations
            SET last_lat = %s, last_lon = %s, updated_at = now()
            WHERE user_id = %s
            """,
            (nlat, nlon, user_id),
        )
        updated += 1
    conn.commit()
    return updated


def main() -> None:
    print(f"simulate_drivers: every {INTERVAL_SECONDS}s, step ~{STEP_KM} km")
    with psycopg.connect(_db_url()) as conn:
        while True:
            n = tick(conn)
            print(f"updated {n} driver location(s)")
            time.sleep(INTERVAL_SECONDS)


if __name__ == "__main__":
    main()