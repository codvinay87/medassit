#!/usr/bin/env python3
"""Replay webhook fixture JSON files against a running API (demo / debug)."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURES = ROOT / "backend" / "tests" / "fixtures" / "webhooks"


def _sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def post_fixture(client: httpx.Client, path: Path, secret: str) -> None:
    payload = json.loads(path.read_text(encoding="utf-8"))
    raw = json.dumps(payload).encode()
    res = client.post(
        "/webhooks/orders",
        content=raw,
        headers={
            "Content-Type": "application/json",
            "X-Signature": _sign(raw, secret),
        },
    )
    print(f"{path.name} → HTTP {res.status_code}")
    try:
        print(res.json())
    except Exception:
        print(res.text[:200])


def main() -> int:
    parser = argparse.ArgumentParser(description="Replay webhook fixtures")
    parser.add_argument(
        "files",
        nargs="*",
        help="Fixture filenames (default: all *.json in fixtures dir)",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("API_BASE_URL", "http://localhost:8000"),
    )
    parser.add_argument(
        "--fixtures-dir",
        type=Path,
        default=DEFAULT_FIXTURES,
    )
    args = parser.parse_args()
    secret = os.environ.get("ORDER_WEBHOOK_SECRET", "local-order-webhook-secret")
    names = args.files or sorted(p.name for p in args.fixtures_dir.glob("*.json"))
    if not names:
        print("No fixtures found.", file=sys.stderr)
        return 1
    with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=30.0) as client:
        for name in names:
            post_fixture(client, args.fixtures_dir / name, secret)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())