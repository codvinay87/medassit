#!/usr/bin/env python3
"""Send signed demo order webhook events to the backend."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass

API_BASE = os.environ.get("NEXT_PUBLIC_API_BASE_URL", "http://localhost:8000").rstrip("/")
SECRET = os.environ.get("ORDER_WEBHOOK_SECRET", "local-order-webhook-secret")


def sign(body: bytes) -> str:
    return "sha256=" + hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def post_event(payload: dict) -> tuple[int, dict]:
    raw = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{API_BASE}/webhooks/orders",
        data=raw,
        headers={
            "Content-Type": "application/json",
            "X-Signature": sign(raw),
            "X-Event-Id": payload["event_id"],
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.status, json.loads(resp.read().decode())


def scenario_insulin(wait_seconds: int) -> None:
    placed = {
        "event_id": f"evt_insulin_{int(time.time())}",
        "event_type": "order.placed",
        "occurred_at": "2026-12-12T14:58:03+05:30",
        "order": {
            "external_order_id": "BLK-240117",
            "store_code": "DS-SAKET-01",
            "customer": {
                "external_user_id": "cust_001",
                "first_name": "Demo",
                "phone_e164": "+919800000101",
                "email": "customer1@no-email.invalid",
                "telegram_chat_id": None,
                "area_code": "DEL-SAKET",
            },
            "items": [
                {
                    "sku": "INS-GLA-100",
                    "name": "Insulin glargine pen",
                    "qty": 1,
                    "price_paise": 89900,
                }
            ],
        },
    }
    code, body = post_event(placed)
    print("placed", code, body)
    if wait_seconds:
        time.sleep(wait_seconds)
    delivered = {
        "event_id": f"evt_delivered_{int(time.time())}",
        "event_type": "order.delivered",
        "occurred_at": "2026-12-12T15:20:00+05:30",
        "order": {"external_order_id": "BLK-240117"},
        "delivery": {
            "rider_external_id": "rider_1",
            "delivered_at": "2026-12-12T15:20:00+05:30",
        },
    }
    code, body = post_event(delivered)
    print("delivered", code, body)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", default="insulin")
    parser.add_argument("--wait", type=int, default=2)
    args = parser.parse_args()
    if args.scenario == "insulin":
        scenario_insulin(args.wait)
    else:
        print("Unknown scenario", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()