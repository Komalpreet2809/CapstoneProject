"""Replies in Hindi and Hinglish: templates, numbers carried over exactly, English fallback."""

import re
from datetime import date

import pytest

from orchestrator import replies
from orchestrator.localize import RULES, localize

TODAY = date(2026, 12, 7)  # a Monday


def numbers(text: str) -> list[str]:
    return re.findall(r"\d[\d,.]*\d|\d", text)


ENGLISH = [
    "You're below 75 percent in 1 of your 7 courses with classes so far.",
    "CSE 326, Computer Networks is at 73 percent; attend the next 3 classes to reach 75.",
    "Your lowest attendance is in CSE 326, Computer Networks, at 73 percent.",
    "You've attended 24 of 33 classes.",
    "You have 23,500 rupees due in total.",
    "Your Hostel Fee (2nd instalment) has 20,000 rupees pending, due on Sunday, 13 December.",
    "You have 3 classes tomorrow.",
    "You have 1 class on Monday, 14 December after 2 PM.",
    "CSE 316, Operating Systems, at 10 AM in room B3-416.",
    "GEN 231, Professional Communication, at 11 AM in room B3-416, mandatory.",
    "Your next exam is CSE 305, Database Management Systems, End-term, tomorrow at 2 PM.",
    "Your seat is R1-S2 in room A-101, Academic Block A.",
    "You have 4 pending assignments.",
    "Opening Fee Dashboard.",
    "Your latest request, number 1 2 0 9 6, Reference book missing, is open and waiting for "
    "the department.",
    "Your latest hostel leave, from Friday, 11 December to Sunday, 13 December, is pending "
    "approval.",
    "I'll log a Hostel request, Electrical, for BH-3 room 412: Fan is not working.",
    "Done. Your request number is 1 2 1 0 5.",
    "Shall I go ahead? Say yes to go ahead, or no to cancel.",
    "Shall I add what you said to it as a note? Say yes to go ahead, or no to cancel.",
    "Done. I've added your note to request number 1 0 0 1 9.",
    "I couldn't confirm the note was added.",
    "Please check the request in RMS History before trying again.",
]


@pytest.mark.parametrize("lang", ["hi", "hinglish"])
@pytest.mark.parametrize("sentence", ENGLISH)
def test_every_reply_shape_translates_and_keeps_its_numbers(sentence: str, lang: str) -> None:
    out = localize(sentence, lang)
    assert out != sentence, "no template matched"
    assert sorted(numbers(out)) == sorted(numbers(sentence))


def test_hindi_examples() -> None:
    assert localize("You have 23,500 rupees due in total.", "hi") == (
        "आपकी कुल 23,500 रुपये फीस बाकी है।"
    )
    assert localize("You have 3 classes tomorrow.", "hi") == "कल आपकी 3 क्लास हैं।"
    assert localize("You have 1 class on Monday, 14 December after 2 PM.", "hi") == (
        "सोमवार, 14 दिसंबर को 2 PM के बाद आपकी 1 क्लास है।"
    )


def test_hinglish_examples() -> None:
    assert localize("Opening Fee Dashboard.", "hinglish") == "Fee Dashboard khol raha hoon."
    assert localize(
        "Your latest hostel leave, from Friday, 11 December to Sunday, 13 December, is pending "
        "approval.",
        "hinglish",
    ) == (
        "Aapki aakhri hostel leave, Shukravar, 11 December se Ravivar, 13 December tak, "
        "ka approval pending hai."
    )


def test_unknown_sentences_and_other_languages_stay_english() -> None:
    assert localize("Something with no template.", "hi") == "Something with no template."
    assert localize("You have 3 classes tomorrow.", "en") == "You have 3 classes tomorrow."
    assert localize("You have 3 classes tomorrow.", "pa") == "You have 3 classes tomorrow."


def test_templates_cover_real_reply_builders() -> None:
    """Sentences produced by replies.py itself, not hand-written copies, get translated."""
    reply = replies.leave_readback(
        {"from_date": "2026-12-11", "to_date": "2026-12-13", "reason": "Family wedding"}, TODAY
    )
    for s in reply.sentences:
        assert localize(s, "hi") != s
    assert len(RULES) >= 50
