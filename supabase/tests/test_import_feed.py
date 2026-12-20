from __future__ import annotations

import importlib.util
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
IMPORT_DIR = ROOT / "supabase" / "import"
SAMPLE = IMPORT_DIR / "sample_feed.json"


def _import_module():
    path = IMPORT_DIR / "import_feed.py"
    spec = importlib.util.spec_from_file_location("import_feed", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _db_url() -> str:
    url = os.environ.get("SUPABASE_IMPORT_DB_URL", "").strip()
    if not url:
        pytest.skip("SUPABASE_IMPORT_DB_URL not set")
    return url.replace("postgresql+psycopg://", "postgresql://")


def _admin_url() -> str:
    return os.environ.get(
        "SUPABASE_TEST_ADMIN_URL",
        "postgresql://postgres:postgres@127.0.0.1:54322/postgres",
    )


def _truncate_import_catalog() -> None:
    with psycopg.connect(_admin_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM public.partner_products
                WHERE partner_id = 'serendy' AND partner_sku LIKE 'SKU-%'
                """
            )
            cur.execute("TRUNCATE public.feed_sync_errors RESTART IDENTITY CASCADE")
            cur.execute("TRUNCATE public.feed_sync_runs RESTART IDENTITY CASCADE")
        conn.commit()


@pytest.fixture(scope="module", autouse=True)
def _local_serendy_passwords():
    script = ROOT / "supabase" / "scripts" / "set_local_role_passwords.sh"
    if script.is_file():
        subprocess.run(["bash", str(script)], check=True, cwd=ROOT)


@pytest.fixture(scope="module")
def import_mod():
    return _import_module()


def test_first_run_inserts_and_rejects(import_mod, caplog):
    _truncate_import_catalog()
    with caplog.at_level(logging.INFO):
        stats = import_mod.run_import(SAMPLE)
    assert stats["inserted"] == 40
    assert stats["updated"] == 0
    assert stats["rejected"] == 2
    assert stats["skipped"] == 0
    assert any("FEED_IMPORT_STARTED" in r.message for r in caplog.records)
    assert any("Row 14 rejected" in r.message for r in caplog.records)
    assert any("40 inserted" in r.message for r in caplog.records)


def test_second_run_skips_all(import_mod, caplog):
    _truncate_import_catalog()
    import_mod.run_import(SAMPLE)
    with caplog.at_level(logging.INFO):
        stats = import_mod.run_import(SAMPLE, second_pass_log=True)
    assert stats["inserted"] == 0
    assert stats["updated"] == 0
    assert stats["skipped"] == 40
    assert stats["rejected"] == 2
    assert any(
        "0 inserted, 0 updated, 40 skipped, 2 rejected" in r.message for r in caplog.records
    )


def test_bad_rows_file_still_imports_valid(import_mod, tmp_path):
    _truncate_import_catalog()
    bad = IMPORT_DIR / "sample_feed_bad_rows.json"
    rows = json.loads(bad.read_text())
    assert len(rows) >= 2
    stats = import_mod.run_import(bad)
    assert stats["inserted"] >= 1
    assert stats["rejected"] >= 1