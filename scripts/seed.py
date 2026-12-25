#!/usr/bin/env python3
"""Idempotent demo seed — safe to run multiple times."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from dotenv import load_dotenv  # type: ignore[import-untyped]
from sqlalchemy import create_engine, text

from app.shared.security import hash_password

load_dotenv(ROOT / ".env")

DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    print("DATABASE_URL not set", file=sys.stderr)
    sys.exit(1)

engine = create_engine(DATABASE_URL)
PWD = os.environ.get("DEMO_SEED_PASSWORD", "demo-password")
WALLET = int(os.environ.get("DEMO_WALLET_START_PAISE", "100000"))


def role_id(conn, code: str) -> int:
    return conn.execute(text("SELECT id FROM roles WHERE code = :c"), {"c": code}).scalar_one()


def upsert_user(
    conn,
    *,
    email: str,
    full_name: str,
    phone: str,
    role_codes: list[str],
    external_id: str | None = None,
    telegram: str | None = None,
) -> None:
    existing = conn.execute(
        text("SELECT id FROM users WHERE email = :e"),
        {"e": email},
    ).scalar_one_or_none()
    if existing:
        return
    uid = conn.execute(
        text(
            """
            INSERT INTO users (full_name, email, phone_e164, password_hash, external_user_id, telegram_chat_id)
            VALUES (:name, :email, :phone, :ph, :ext, :tg)
            RETURNING id
            """
        ),
        {
            "name": full_name,
            "email": email,
            "phone": phone,
            "ph": hash_password(PWD),
            "ext": external_id,
            "tg": telegram,
        },
    ).scalar_one()
    for code in role_codes:
        conn.execute(
            text(
                "INSERT INTO user_roles (user_id, role_id) VALUES (:u, :r) ON CONFLICT DO NOTHING"
            ),
            {"u": uid, "r": role_id(conn, code)},
        )


def seed() -> None:
    with engine.begin() as conn:
        areas = [
            ("DEL-SAKET", "Saket", "New Delhi"),
            ("DEL-CP", "Connaught Place", "New Delhi"),
            ("DEL-ROH", "Rohini", "New Delhi"),
        ]
        for code, name, city in areas:
            conn.execute(
                text(
                    """
                    INSERT INTO areas (code, name, city) VALUES (:c, :n, :city)
                    ON CONFLICT (code) DO NOTHING
                    """
                ),
                {"c": code, "n": name, "city": city},
            )

        area_ids = {
            row[0]: row[1]
            for row in conn.execute(text("SELECT code, id FROM areas")).fetchall()
        }

        stores = [
            ("DS-SAKET-01", "MedQuick Saket", "DEL-SAKET"),
            ("DS-CP-01", "MedQuick CP", "DEL-CP"),
        ]
        for code, name, area_code in stores:
            conn.execute(
                text(
                    """
                    INSERT INTO stores (code, name, area_id)
                    VALUES (:c, :n, :a)
                    ON CONFLICT (code) DO NOTHING
                    """
                ),
                {"c": code, "n": name, "a": area_ids[area_code]},
            )

        upsert_user(
            conn,
            email="admin@demo",
            full_name="Admin Demo",
            phone="+919800000001",
            role_codes=["admin"],
            external_id="admin_1",
        )
        for i in range(1, 4):
            upsert_user(
                conn,
                email=f"support{i}@demo" if i > 1 else "support@demo",
                full_name=f"Medical Agent {i}",
                phone=f"+91980000001{i}",
                role_codes=["medical_support"],
                external_id=f"agent_{i}",
            )
        for i in range(1, 3):
            upsert_user(
                conn,
                email=f"rider{i}@demo",
                full_name=f"Rider {i}",
                phone=f"+91980000002{i}",
                role_codes=["rider"],
                external_id=f"rider_{i}",
            )
        for i in range(1, 3):
            upsert_user(
                conn,
                email=f"driver{i}@demo",
                full_name=f"Driver {i}",
                phone=f"+91980000003{i}",
                role_codes=["ambulance_driver"],
                external_id=f"driver_{i}",
            )
        for i in range(1, 3):
            upsert_user(
                conn,
                email=f"store{i}@demo",
                full_name=f"Store Op {i}",
                phone=f"+91980000004{i}",
                role_codes=["store_operator"],
                external_id=f"store_op_{i}",
            )

        demo_phone = os.environ.get("DEMO_CUSTOMER_PHONE")
        if demo_phone and demo_phone != "<PLACEHOLDER>":
            upsert_user(
                conn,
                email="vinay.customer@example.com",
                full_name="Vinay Demo Customer",
                phone=demo_phone,
                role_codes=["customer"],
                external_id="cust_vinay",
            )

        for i in range(1, 11):
            upsert_user(
                conn,
                email=f"customer{i}@no-email.invalid",
                full_name=f"Demo Customer {i}",
                phone=f"+9198000001{i:02d}",
                role_codes=["customer"],
                external_id=f"cust_{i:03d}",
            )

        saket = area_ids["DEL-SAKET"]
        customers = conn.execute(
            text(
                """
                SELECT u.id FROM users u
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id AND r.code = 'customer'
                """
            )
        ).fetchall()
        for idx, (cid,) in enumerate(customers):
            conn.execute(
                text(
                    """
                    INSERT INTO addresses (user_id, area_id, label, line1, pincode, lat, lon)
                    SELECT :u, :a, 'Home', :line, '110017', :lat, :lon
                    WHERE NOT EXISTS (SELECT 1 FROM addresses WHERE user_id = :u)
                    """
                ),
                {
                    "u": cid,
                    "a": saket,
                    "line": f"Flat {idx + 1}B, Saket, New Delhi",
                    "lat": 28.5244 + idx * 0.001,
                    "lon": 77.2066 + idx * 0.001,
                },
            )
            conn.execute(
                text(
                    """
                    INSERT INTO wallets (user_id, balance_paise)
                    VALUES (:u, 0)
                    ON CONFLICT (user_id) DO NOTHING
                    """
                ),
                {"u": cid},
            )
            has_credit = conn.execute(
                text(
                    """
                    SELECT 1 FROM wallet_transactions
                    WHERE user_id = :u AND type = 'seed_credit'
                    LIMIT 1
                    """
                ),
                {"u": cid},
            ).scalar_one_or_none()
            if not has_credit:
                conn.execute(
                    text(
                        """
                        UPDATE wallets SET balance_paise = balance_paise + :amt, updated_at = now()
                        WHERE user_id = :u
                        """
                    ),
                    {"u": cid, "amt": WALLET},
                )
                bal = conn.execute(
                    text("SELECT balance_paise FROM wallets WHERE user_id = :u"),
                    {"u": cid},
                ).scalar_one()
                conn.execute(
                    text(
                        """
                        INSERT INTO wallet_transactions
                          (user_id, type, amount_paise, balance_after_paise)
                        VALUES (:u, 'seed_credit', :amt, :bal)
                        """
                    ),
                    {"u": cid, "amt": WALLET, "bal": bal},
                )

        store_map = {
            row[0]: row[1]
            for row in conn.execute(text("SELECT code, id FROM stores")).fetchall()
        }
        store_ops = conn.execute(
            text(
                """
                SELECT u.id, u.email FROM users u
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id AND r.code = 'store_operator'
                ORDER BY u.email
                """
            )
        ).fetchall()
        for i, (uid, _) in enumerate(store_ops):
            store_code = stores[i % len(stores)][0]
            conn.execute(
                text(
                    """
                    INSERT INTO store_staff (store_id, user_id)
                    VALUES (:s, :u) ON CONFLICT DO NOTHING
                    """
                ),
                {"s": store_map[store_code], "u": uid},
            )

        drivers = conn.execute(
            text(
                """
                SELECT u.id FROM users u
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id AND r.code = 'ambulance_driver'
                ORDER BY u.email
                """
            )
        ).fetchall()
        coords = [(28.52, 77.21), (28.54, 77.19)]
        for (uid,), (lat, lon) in zip(drivers, coords, strict=False):
            conn.execute(
                text(
                    """
                    INSERT INTO driver_locations (user_id, home_lat, home_lon, last_lat, last_lon)
                    VALUES (:u, :lat, :lon, :lat, :lon)
                    ON CONFLICT (user_id) DO NOTHING
                    """
                ),
                {"u": uid, "lat": lat, "lon": lon},
            )

        life_saving_skus = {
            "INS-GLA-100",
            "ADR-AUO-03",
            "SAL-INH-200",
            "NTG-TAB-025",
            "GLU-KIT-01",
            "EPI-PEN-05",
            "MET-500",
            "AMI-50",
        }
        for n in range(1, 31):
            sku = f"MED-{n:03d}"
            if n <= 8:
                sku = list(life_saving_skus)[n - 1]
            ls = sku in life_saving_skus
            price = 89900 if sku == "INS-GLA-100" else (5000 + n * 100)
            conn.execute(
                text(
                    """
                    INSERT INTO medicines (sku, name, generic_name, form, strength, is_life_saving, price_paise)
                    VALUES (:sku, :name, :gen, 'tablet', 'standard', :ls, :price)
                    ON CONFLICT (sku) DO NOTHING
                    """
                ),
                {
                    "sku": sku,
                    "name": f"Medicine {sku}" if not ls else f"Life-saving {sku}",
                    "gen": f"Generic {sku}",
                    "ls": ls,
                    "price": price,
                },
            )

        cp_store = store_map.get("DS-CP-01")
        cust_row = conn.execute(
            text("SELECT id FROM users WHERE email = 'customer1@no-email.invalid'")
        ).fetchone()
        if cp_store and cust_row:
            addr_id = conn.execute(
                text(
                    "SELECT id FROM addresses WHERE user_id = :u ORDER BY created_at LIMIT 1"
                ),
                {"u": cust_row[0]},
            ).scalar_one_or_none()
            if addr_id:
                conn.execute(
                    text(
                        """
                        INSERT INTO orders (
                          external_order_id, customer_id, store_id, address_id,
                          status, has_life_saving, alert_status, placed_at
                        ) VALUES (
                          'BLK-SEED-CP-01', :cust, :store, :addr,
                          'placed', false, 'NONE', now()
                        )
                        ON CONFLICT (external_order_id) DO NOTHING
                        """
                    ),
                    {"cust": cust_row[0], "store": cp_store, "addr": addr_id},
                )

    print("Seed complete (idempotent).")


if __name__ == "__main__":
    seed()