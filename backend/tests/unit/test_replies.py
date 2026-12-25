import pytest

from app.domain.replies import UNMATCHED_REPLY_TEXT, detect_choice, parse_reply_text

REPLY_CASES = [
    ("1 MA-7F3K", "MA-7F3K", "ALL_GOOD", 1),
    ("3 MA-AB12", "MA-AB12", "AMBULANCE", 3),
    ("2 ma-zz99", "MA-ZZ99", "TALK", 2),
    ("4 MA-1A2B", "MA-1A2B", "OTHER", 4),
    ("  1   MA-7F3K  ", "MA-7F3K", "ALL_GOOD", 1),
    ("ALL GOOD MA-7F3K", "MA-7F3K", "ALL_GOOD", 1),
    ("OK MA-7F3K", "MA-7F3K", "ALL_GOOD", 1),
    ("FINE MA-7F3K", "MA-7F3K", "ALL_GOOD", 1),
    ("TALK MA-7F3K", "MA-7F3K", "TALK", 2),
    ("CALL ME MA-7F3K", "MA-7F3K", "TALK", 2),
    ("AMBULANCE MA-7F3K", "MA-7F3K", "AMBULANCE", 3),
    ("EMERGENCY MA-7F3K", "MA-7F3K", "AMBULANCE", 3),
    ("HELP MA-7F3K", "MA-7F3K", "AMBULANCE", 3),
    ("OTHER MA-7F3K", "MA-7F3K", "OTHER", 4),
    ("3 MA-7F3K please", "MA-7F3K", "AMBULANCE", 3),
    ("ma-7f3k 1", "MA-7F3K", "ALL_GOOD", 1),
    ("no code here", None, None, None),
    ("HELLO", None, None, None),
    ("MA-7F3K", "MA-7F3K", None, None),
    ("2", None, "TALK", 2),
    ("AMBULANCE", None, "AMBULANCE", 3),
    ("ALL GOOD", None, "ALL_GOOD", 1),
    ("other stuff 4 MA-X9Y8 tail", "MA-X9Y8", "OTHER", 4),
]


@pytest.mark.parametrize("raw,code,choice,digit", REPLY_CASES)
def test_parse_reply_text(raw, code, choice, digit):
    parsed = parse_reply_text(raw)
    assert parsed.session_code == code
    assert parsed.choice == choice
    assert parsed.digit == digit


def test_unmatched_reply_constant():
    assert "MA-7F3K" in UNMATCHED_REPLY_TEXT


def test_detect_choice_keywords():
    assert detect_choice("PLEASE CALL BACK")[0] == "TALK"