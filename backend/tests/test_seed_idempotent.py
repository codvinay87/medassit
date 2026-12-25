"""Run via integration when DB is up: python ../scripts/seed.py twice."""

import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.integration
def test_seed_twice_same_counts():
    db_url = __import__("os").environ.get("DATABASE_URL")
    if not db_url:
        pytest.skip("DATABASE_URL not set")
    engine = create_engine(db_url)
    seed_script = ROOT / "scripts" / "seed.py"

    def counts():
        with engine.connect() as conn:
            users = conn.execute(text("SELECT count(*) FROM users")).scalar()
            wallets = conn.execute(text("SELECT sum(balance_paise) FROM wallets")).scalar()
            return users, wallets

    before = counts()
    subprocess.check_call([sys.executable, str(seed_script)], cwd=ROOT / "backend")
    mid = counts()
    subprocess.check_call([sys.executable, str(seed_script)], cwd=ROOT / "backend")
    after = counts()
    assert mid == after
    assert before[0] <= after[0]