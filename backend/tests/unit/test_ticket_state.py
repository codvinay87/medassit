import pytest

from app.domain.ticket_state import (
    ALLOWED_TRANSITIONS,
    InvalidTransition,
    next_status,
    ticket_event_for_choice,
)


def test_checkin_sent_from_open():
    assert next_status("OPEN", "checkin_sent") == "CHECKIN_SENT"


def test_reply_all_good_resolves():
    assert next_status("CHECKIN_SENT", "reply_all_good") == "RESOLVED"


def test_reply_ambulance_escalates():
    assert next_status("CHECKIN_SENT", "reply_ambulance") == "ESCALATED"


def test_reply_talk_needs_callback():
    assert next_status("CHECKIN_SENT", "reply_talk") == "NEEDS_CALLBACK"


def test_no_reply_timeout():
    assert next_status("CHECKIN_SENT", "no_reply_timeout") == "NEEDS_CALLBACK"


def test_call_not_reachable_from_open():
    assert next_status("OPEN", "call_not_reachable") == "NEEDS_CALLBACK"


def test_resolved_close():
    assert next_status("RESOLVED", "close") == "CLOSED"


def test_invalid_transition_raises():
    with pytest.raises(InvalidTransition) as exc:
        next_status("CLOSED", "reply_all_good")
    assert exc.value.code == "INVALID_TRANSITION"


def test_escalated_to_ambulance_assigned():
    assert next_status("ESCALATED", "ambulance_booked") == "AMBULANCE_ASSIGNED"


@pytest.mark.parametrize("choice,event", [
    ("ALL_GOOD", "reply_all_good"),
    ("TALK", "reply_talk"),
    ("AMBULANCE", "reply_ambulance"),
    ("OTHER", "reply_other"),
])
def test_ticket_event_for_choice(choice, event):
    assert ticket_event_for_choice(choice) == event


def test_transition_table_has_no_empty_targets():
    for key, dest in ALLOWED_TRANSITIONS.items():
        assert key[0] and key[1] and dest