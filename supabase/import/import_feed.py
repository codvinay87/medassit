#!/usr/bin/env python3
"""Idempotent Serendy catalog import (R-107). Uses SUPABASE_IMPORT_DB_URL only."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import psycopg

LOG = logging.getLogger("feed_import")
URL_RE = re.compile(r"^https?://", re.I)


def _db_url() -> str:
    raw = os.environ.get("SUPABASE_IMPORT_DB_URL", "").strip()
    if not raw:
        raise SystemExit("SUPABASE_IMPORT_DB_URL is not set")
    return raw.replace("postgresql+psycopg://", "postgresql://")


def _normalize_row(row: dict) -> dict | None:
    partner_id = (row.get("partner_id") or "").strip()
    partner_sku = (row.get("partner_sku") or "").strip()
    name = (row.get("name") or "").strip()
    if not partner_id or not partner_sku or not name:
        return None
    try:
        price = int(row.get("price_paise"))
    except (TypeError, ValueError):
        return None
    category = (row.get("category") or "").strip() or None
    brand = (row.get("brand") or "").strip() or None
    image_url = (row.get("image_url") or "").strip() or None
    return {
        "partner_id": partner_id,
        "partner_sku": partner_sku,
        "name": name,
        "category": category,
        "brand": brand,
        "image_url": image_url,
        "price_paise": price,
    }


def _content_hash(norm: dict) -> str:
    payload = "|".join(
        [
            norm["partner_id"],
            norm["partner_sku"],
            norm["name"],
            norm["category"] or "",
            norm["brand"] or "",
            norm["image_url"] or "",
            str(norm["price_paise"]),
        ]
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _reject_reason(norm: dict | None, row: dict) -> str | None:
    if norm is None:
        if not (row.get("name") or "").strip():
            return "name is required"
        return "row failed validation"
    if norm["price_paise"] < 0:
        return "price is negative"
    if norm["image_url"]:
        parsed = urlparse(norm["image_url"])
        if not URL_RE.match(norm["image_url"]) or not parsed.netloc:
            return "image_url is invalid"
    return None


def run_import(path: Path, *, second_pass_log: bool = False) -> dict[str, int]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise SystemExit("Feed file must be a JSON array")

    source_name = path.name
    LOG.info(
        "FEED_IMPORT_STARTED | Feed import started from %s as serendy_importer",
        source_name,
    )

    stats = {"inserted": 0, "updated": 0, "skipped": 0, "rejected": 0, "seen": len(rows)}
    with psycopg.connect(_db_url(), autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.feed_sync_runs (source_url, status)
                VALUES (%s, 'running')
                RETURNING id
                """,
                (str(path),),
            )
            run_id = cur.fetchone()[0]
            now = datetime.now(timezone.utc)

            for idx, raw in enumerate(rows, start=1):
                if not isinstance(raw, dict):
                    stats["rejected"] += 1
                    _log_reject(idx, "row is not an object")
                    cur.execute(
                        """
                        INSERT INTO public.feed_sync_errors (run_id, row_number, reason, raw_row)
                        VALUES (%s, %s, %s, %s::jsonb)
                        """,
                        (run_id, idx, "row is not an object", json.dumps(raw)),
                    )
                    continue

                norm = _normalize_row(raw)
                reason = _reject_reason(norm, raw)
                if reason:
                    stats["rejected"] += 1
                    _log_reject(idx, reason)
                    cur.execute(
                        """
                        INSERT INTO public.feed_sync_errors (run_id, row_number, reason, raw_row)
                        VALUES (%s, %s, %s, %s::jsonb)
                        """,
                        (run_id, idx, reason, json.dumps(raw)),
                    )
                    continue

                assert norm is not None
                digest = _content_hash(norm)
                cur.execute(
                    """
                    SELECT id, content_hash FROM public.partner_products
                    WHERE partner_id = %s AND partner_sku = %s
                    """,
                    (norm["partner_id"], norm["partner_sku"]),
                )
                existing = cur.fetchone()
                if existing is None:
                    cur.execute(
                        """
                        INSERT INTO public.partner_products (
                          partner_id, partner_sku, name, category, brand, image_url,
                          price_paise, content_hash, last_sync_run_id, last_synced_at
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        """,
                        (
                            norm["partner_id"],
                            norm["partner_sku"],
                            norm["name"],
                            norm["category"],
                            norm["brand"],
                            norm["image_url"],
                            norm["price_paise"],
                            digest,
                            run_id,
                            now,
                        ),
                    )
                    stats["inserted"] += 1
                elif existing[1] == digest:
                    stats["skipped"] += 1
                else:
                    cur.execute(
                        """
                        UPDATE public.partner_products
                        SET name = %s, category = %s, brand = %s, image_url = %s,
                            price_paise = %s, content_hash = %s,
                            last_sync_run_id = %s, last_synced_at = %s, updated_at = now()
                        WHERE id = %s
                        """,
                        (
                            norm["name"],
                            norm["category"],
                            norm["brand"],
                            norm["image_url"],
                            norm["price_paise"],
                            digest,
                            run_id,
                            now,
                            existing[0],
                        ),
                    )
                    stats["updated"] += 1

            cur.execute(
                """
                UPDATE public.feed_sync_runs
                SET status = 'succeeded', finished_at = now(),
                    rows_seen = %s, rows_inserted = %s, rows_updated = %s,
                    rows_skipped = %s, rows_invalid = %s
                WHERE id = %s
                """,
                (
                    stats["seen"],
                    stats["inserted"],
                    stats["updated"],
                    stats["skipped"],
                    stats["rejected"],
                    run_id,
                ),
            )
        conn.commit()

    if second_pass_log:
        LOG.info(
            "FEED_IMPORT_DONE | Second run: %s inserted, %s updated, %s skipped, %s rejected",
            stats["inserted"],
            stats["updated"],
            stats["skipped"],
            stats["rejected"],
        )
    else:
        LOG.info(
            "FEED_IMPORT_DONE | Feed import finished: %s inserted, %s updated, %s rejected, %s skipped",
            stats["inserted"],
            stats["updated"],
            stats["rejected"],
            stats["skipped"],
        )
    return stats


def _log_reject(row_number: int, reason: str) -> None:
    if reason == "price is negative":
        LOG.warning(
            'FEED_ROW_REJECTED | Row %s rejected: reason="%s"',
            row_number,
            reason,
        )
    else:
        LOG.warning("FEED_ROW_REJECTED | Row %s rejected: reason=%r", row_number, reason)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description="Import Serendy partner catalog JSON")
    parser.add_argument(
        "path",
        nargs="?",
        default=str(Path(__file__).resolve().parent / "sample_feed.json"),
    )
    parser.add_argument("--second-pass", action="store_true", help="Log second-run summary wording")
    args = parser.parse_args()
    path = Path(args.path).resolve()
    if not path.is_file():
        LOG.error("Feed file not found: %s", path)
        return 1
    run_import(path, second_pass_log=args.second_pass)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())