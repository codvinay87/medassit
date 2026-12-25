from __future__ import annotations

import os
import psycopg
import pytest

AREA_A = "a1111111-1111-1111-1111-111111111111"
AREA_B = "a2222222-2222-2222-2222-222222222222"
USER_A = "b1111111-1111-1111-1111-111111111111"
USER_B = "b2222222-2222-2222-2222-222222222222"
ITEM_A = "d1111111-1111-1111-1111-111111111111"
ITEM_B = "d2222222-2222-2222-2222-222222222222"


def _supabase_app_url() -> str | None:
    url = os.environ.get("SUPABASE_DB_URL", "").strip()
    if not url:
        return None
    return url.replace("postgresql+psycopg://", "postgresql://")


def _supabase_admin_url() -> str:
    return os.environ.get(
        "SUPABASE_TEST_ADMIN_URL",
        "postgresql://postgres:postgres@127.0.0.1:54322/postgres",
    )


@pytest.fixture
def feed_customer(client):
    login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "customer1@no-email.invalid",
            "password": os.environ.get("DEMO_SEED_PASSWORD", "demo-password"),
        },
    )
    if login.status_code != 200:
        pytest.skip("main DB seed customer not available")
    body = login.json()
    user_id = body["user"]["id"] if "user" in body else None
    if not user_id:
        me = client.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {body['access_token']}"},
        ).json()
        user_id = me["id"]

    with psycopg.connect(_supabase_admin_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO public.profiles (id, display_name, area_id)
                VALUES (%s, %s, %s)
                ON CONFLICT (id) DO UPDATE SET area_id = EXCLUDED.area_id, display_name = EXCLUDED.display_name
                """,
                (user_id, "Demo Customer", AREA_A),
            )
            cur.execute(
                """
                INSERT INTO public.partner_products (
                  id, partner_id, partner_sku, name, category, brand, image_url, price_paise, content_hash
                )
                VALUES (%s, 'serendy', 'SEED-SKU-A', 'Demo kettle', 'home', 'Serendy',
                        'https://example.com/kettle.jpg', 49900, 'seed-hash-a')
                ON CONFLICT (partner_id, partner_sku) DO NOTHING
                """,
                ("c1111111-1111-1111-1111-111111111111",),
            )
            cur.execute(
                """
                INSERT INTO public.items (
                  id, author_id, partner_product_id, area_id, feedback, rating, is_anonymous
                )
                VALUES (%s, %s, %s, %s, %s, 5, false)
                ON CONFLICT (id) DO UPDATE SET author_id = EXCLUDED.author_id, area_id = EXCLUDED.area_id
                """,
                (
                    ITEM_A,
                    user_id,
                    "c1111111-1111-1111-1111-111111111111",
                    AREA_A,
                    "Seeded for feed API test",
                ),
            )
        conn.commit()

    from app.supabase_db import get_supabase_engine

    get_supabase_engine.cache_clear()

    return {"token": body["access_token"], "id": user_id}


def test_feed_requires_customer_role(client, support_token):
    if not _supabase_app_url():
        pytest.skip("SUPABASE_DB_URL not configured")
    res = client.get(
        "/api/v1/feed",
        headers={"Authorization": f"Bearer {support_token}"},
    )
    assert res.status_code == 403


def test_feed_area_scoped(client, feed_customer):
    if not _supabase_app_url():
        pytest.skip("SUPABASE_DB_URL not configured")
    headers = {"Authorization": f"Bearer {feed_customer['token']}"}
    res = client.get("/api/v1/feed?tab=trending", headers=headers)
    assert res.status_code == 200
    items = res.json()["items"]
    ids = {row["item_id"] for row in items}
    assert ITEM_A in ids
    assert "d2222222-2222-2222-2222-222222222222" not in ids


def test_feed_save_unsave(client, feed_customer):
    if not _supabase_app_url():
        pytest.skip("SUPABASE_DB_URL not configured")
    headers = {"Authorization": f"Bearer {feed_customer['token']}"}
    save = client.post(f"/api/v1/feed/items/{ITEM_A}/save", headers=headers)
    assert save.status_code == 200
    saved = client.get("/api/v1/feed?tab=saved", headers=headers).json()["items"]
    assert any(i["item_id"] == ITEM_A for i in saved)
    unsave = client.delete(f"/api/v1/feed/items/{ITEM_A}/save", headers=headers)
    assert unsave.status_code == 200


def test_feed_without_claims_returns_nothing():
    url = _supabase_app_url()
    if not url:
        pytest.skip("SUPABASE_DB_URL not configured")
    with psycopg.connect(url) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM public.area_feed")
            count = cur.fetchone()[0]
    assert count == 0


def test_settings_excludes_import_db_url():
    from app.config import Settings

    fields = Settings.model_fields
    assert "supabase_import_db_url" not in fields


def _ensure_seed_feed_rows() -> None:
    """Area A/B items for isolation test (idempotent)."""
    with psycopg.connect(_supabase_admin_url()) as conn:
        with conn.cursor() as cur:
            for sku, pid, iid, aid, uid in (
                (
                    "SEED-SKU-A",
                    "c1111111-1111-1111-1111-111111111111",
                    ITEM_A,
                    AREA_A,
                    USER_A,
                ),
                (
                    "SEED-SKU-B",
                    "c2222222-2222-2222-2222-222222222222",
                    ITEM_B,
                    AREA_B,
                    USER_B,
                ),
            ):
                cur.execute(
                    """
                    INSERT INTO public.partner_products (
                      id, partner_id, partner_sku, name, category, brand, image_url,
                      price_paise, content_hash
                    )
                    VALUES (%s, 'serendy', %s, 'Demo', 'home', 'Serendy',
                            'https://example.com/x.jpg', 1000, %s)
                    ON CONFLICT (partner_id, partner_sku) DO NOTHING
                    """,
                    (pid, sku, f"seed-{sku}"),
                )
                cur.execute(
                    """
                    INSERT INTO public.items (
                      id, author_id, partner_product_id, area_id, feedback, rating, is_anonymous
                    )
                    VALUES (%s, %s, %s, %s, 'Isolation test row', 4, false)
                    ON CONFLICT (id) DO UPDATE SET area_id = EXCLUDED.area_id
                    """,
                    (iid, uid, pid, aid),
                )
        conn.commit()


def test_feed_rls_claims_do_not_leak_on_pooled_connection():
    """Two users, one pooled engine: second request must not inherit first user's JWT claims."""
    if not _supabase_app_url():
        pytest.skip("SUPABASE_DB_URL not configured")

    _ensure_seed_feed_rows()

    from sqlalchemy import create_engine, pool, text

    from app.services import feed as feed_service
    from app.supabase_db import get_supabase_engine, supabase_user_connection

    get_supabase_engine.cache_clear()
    engine = create_engine(
        os.environ["SUPABASE_DB_URL"],
        poolclass=pool.QueuePool,
        pool_size=1,
        max_overflow=0,
    )

    # Patch service layer to use our single-connection pool for this test.
    import app.supabase_db as sdb

    original = sdb.get_supabase_engine
    sdb.get_supabase_engine = lambda: engine  # type: ignore[assignment]
    try:
        items_a_first = feed_service.list_feed_items(USER_A)
        items_b = feed_service.list_feed_items(USER_B)
        items_a_second = feed_service.list_feed_items(USER_A)

        def _ids(rows):
            return {str(row["item_id"]) for row in rows}

        ids_b = _ids(items_b)
        assert ITEM_A in _ids(items_a_first)
        assert ITEM_A not in ids_b
        assert ITEM_B in ids_b
        assert ITEM_A in _ids(items_a_second)

        with supabase_user_connection(USER_B) as conn:
            claims = conn.execute(
                text("SELECT current_setting('request.jwt.claims', true)")
            ).scalar_one()
            assert USER_B in claims
            assert USER_A not in claims
    finally:
        sdb.get_supabase_engine = original
        get_supabase_engine.cache_clear()
        engine.dispose()