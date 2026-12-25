from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.shared.errors import AppError

# (from_status, event) -> to_status — single source of truth (PLAN §4.6)
ALLOWED_TRANSITIONS: dict[tuple[str, str], str] = {
    ("OPEN", "checkin_sent"): "CHECKIN_SENT",
    ("OPEN", "cancelled"): "CANCELLED",
    ("OPEN", "call_not_reachable"): "NEEDS_CALLBACK",
    ("CHECKIN_SENT", "reply_all_good"): "RESOLVED",
    ("CHECKIN_SENT", "reply_ambulance"): "ESCALATED",
    ("CHECKIN_SENT", "reply_talk"): "NEEDS_CALLBACK",
    ("CHECKIN_SENT", "reply_other"): "NEEDS_CALLBACK",
    ("CHECKIN_SENT", "no_reply_timeout"): "NEEDS_CALLBACK",
    ("NEEDS_CALLBACK", "agent_resolved"): "RESOLVED",
    ("NEEDS_CALLBACK", "agent_escalate"): "ESCALATED",
    ("ESCALATED", "ambulance_booked"): "AMBULANCE_ASSIGNED",
    ("ESCALATED", "false_alarm"): "RESOLVED",
    ("AMBULANCE_ASSIGNED", "ambulance_completed"): "AMBULANCE_COMPLETED",
    ("AMBULANCE_COMPLETED", "agent_resolved"): "RESOLVED",
    ("RESOLVED", "close"): "CLOSED",
}


class InvalidTransition(AppError):
    def __init__(self, from_status: str, event: str) -> None:
        super().__init__(
            "INVALID_TRANSITION",
            f"Cannot apply event {event} from status {from_status}",
            409,
        )


def next_status(current: str, event: str) -> str:
    key = (current, event)
    if key not in ALLOWED_TRANSITIONS:
        raise InvalidTransition(current, event)
    return ALLOWED_TRANSITIONS[key]


@dataclass
class TransitionResult:
    ticket_id: UUID
    from_status: str
    to_status: str


def ticket_event_for_choice(choice: str) -> str:
    mapping = {
        "ALL_GOOD": "reply_all_good",
        "TALK": "reply_talk",
        "AMBULANCE": "reply_ambulance",
        "OTHER": "reply_other",
    }
    if choice not in mapping:
        raise ValueError(f"unknown choice {choice}")
    return mapping[choice]