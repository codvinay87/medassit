from __future__ import annotations

import os
import re
from pathlib import Path

import psycopg
import pytest

ROOT = Path(__file__).resolve().parents[2]
MIGRATION = ROOT / "supabase/migrations/20260215120007_area_feed_grant_authenticated.sql"


def _admin_url() -> str:
    return os.environ.get(
        "SUPABASE_TEST_ADMIN_URL",
        "postgresql://postgres:postgres@127.0.0.1:54322/postgres",
    )


def _plain_url() -> str:
    url = os.environ.get(
        "TEST_DATABASE_URL",
        "postgresql+psycopg://medassist:medassist@localhost:5433/medassist_test",
    )
    return url.replace("postgresql+psycopg://", "postgresql://")


def test_ma_008_authenticated_and_serendy_app_can_select_area_feed():
    try:
        conn = psycopg.connect(_admin_url(), connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("local Supabase not available")
    with conn:
        row = conn.execute(
            "SELECT has_table_privilege('authenticated','public.area_feed','SELECT'),"
            " has_table_privilege('serendy_app','public.area_feed','SELECT')"
        ).fetchone()
    assert row == (True, True)


def test_ma_008_migration_grant_is_guarded():
    sql = MIGRATION.read_text()
    grants = list(re.finditer(r"GRANT\b[^;]*?TO\s+authenticated", sql, re.I | re.S))
    assert len(grants) == 1
    assert re.search(r"DO\s+\$\$", sql)
    assert "pg_roles WHERE rolname = 'authenticated'" in sql
    # grant must sit between the DO block start and its END IF
    do_start = re.search(r"DO\s+\$\$", sql).start()
    guard = sql.index("pg_roles WHERE rolname = 'authenticated'")
    end_if = sql.index("END IF")
    assert do_start < guard < grants[0].start() < end_if
    # no bare top-level grant: strip the DO block and re-check
    outside = sql[:do_start] + sql[sql.rindex("$$") + 2:]
    assert not re.search(r"GRANT\b.*authenticated", outside, re.I | re.S)
    assert not re.search(r"supabase\.co|eyJ|https?://", sql, re.I)


def _plain_conn():
    try:
        return psycopg.connect(_plain_url(), connect_timeout=3)
    except psycopg.OperationalError:
        pytest.skip("plain test Postgres not available")


def test_ma_008_migration_runs_without_authenticated_role():
    conn = _plain_conn()
    try:
        has_role = conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname='authenticated'"
        ).fetchone()
        if has_role:
            pytest.skip("authenticated role already exists on test database")
        conn.execute("CREATE SCHEMA IF NOT EXISTS public")
        conn.execute("CREATE VIEW public.area_feed AS SELECT 1 AS x")
        conn.execute(MIGRATION.read_text())
    finally:
        conn.rollback()
        conn.close()


def test_ma_008_migration_grants_when_role_exists_and_is_idempotent():
    conn = _plain_conn()
    try:
        if conn.execute("SELECT 1 FROM pg_roles WHERE rolname='authenticated'").fetchone():
            pytest.skip("authenticated role already exists on test database")
        conn.execute("CREATE ROLE authenticated NOLOGIN")
        conn.execute("CREATE VIEW public.area_feed AS SELECT 1 AS x")
        sql = MIGRATION.read_text()
        conn.execute(sql)
        conn.execute(sql)
        ok = conn.execute(
            "SELECT has_table_privilege('authenticated','public.area_feed','SELECT')"
        ).fetchone()[0]
        assert ok is True
    finally:
        conn.rollback()
        conn.close()
