from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

Choice = Literal["ALL_GOOD", "TALK", "AMBULANCE", "OTHER"]

SESSION_CODE_RE = re.compile(r"MA-[A-Z0-9]{4}")


@dataclass(frozen=True)
class ParsedReply:
    session_code: str | None
    choice: Choice | None
    digit: int | None
    normalized_text: str


def _digit_to_choice(digit: int) -> Choice | None:
    return {1: "ALL_GOOD", 2: "TALK", 3: "AMBULANCE", 4: "OTHER"}.get(digit)


def detect_choice(upper: str) -> tuple[Choice | None, int | None]:
    """Choice from leading digit 1–4 or keywords (PLAN §4.2.4)."""
    for ch in upper:
        if ch in "1234":
            d = int(ch)
            return _digit_to_choice(d), d
    if any(k in upper for k in ("AMBULANCE", "EMERGENCY", "HELP")):
        return "AMBULANCE", 3
    if any(k in upper for k in ("TALK", "CALL")):
        return "TALK", 2
    if "OTHER" in upper:
        return "OTHER", 4
    if "ALL GOOD" in upper or "ALLGOOD" in upper or " FINE" in f" {upper} " or upper.startswith("OK"):
        return "ALL_GOOD", 1
    if any(w in upper.split() for w in ("OK", "FINE")):
        return "ALL_GOOD", 1
    return None, None


def parse_reply_text(text: str) -> ParsedReply:
    normalized = text.strip().upper()
    match = SESSION_CODE_RE.search(normalized)
    code = match.group(0) if match else None
    choice_text = normalized
    if match:
        choice_text = (normalized[: match.start()] + " " + normalized[match.end() :]).strip()
    choice, digit = detect_choice(choice_text) if choice_text else (None, None)
    return ParsedReply(
        session_code=code,
        choice=choice,
        digit=digit,
        normalized_text=normalized,
    )


UNMATCHED_REPLY_TEXT = (
    "Please reply with the code from our message, for example 1 MA-7F3K"
)