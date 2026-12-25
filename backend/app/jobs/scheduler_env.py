"""Scheduler env guards (no-reply lock bypass is pytest-only)."""

from __future__ import annotations

import os
import sys


def escalation_lock_bypassed() -> bool:
    """NO_REPLY_ESCALATION_SKIP_LOCK is allowed only when pytest loaded the process."""
    if os.environ.get("NO_REPLY_ESCALATION_SKIP_LOCK") != "1":
        return False
    return "pytest" in sys.modules


def assert_no_skip_lock_outside_pytest() -> None:
    if os.environ.get("NO_REPLY_ESCALATION_SKIP_LOCK") == "1" and "pytest" not in sys.modules:
        raise RuntimeError(
            "NO_REPLY_ESCALATION_SKIP_LOCK is set but this is not a pytest run. "
            "Unset it before starting the API or other non-test processes."
        )