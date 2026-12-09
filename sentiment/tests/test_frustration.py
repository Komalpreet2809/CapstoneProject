"""Frustration signals, fusion and the escalation rule (rule 8), table-driven."""

import pytest

from voiceserve_sentiment.frustration import (
    THRESHOLD,
    Signals,
    Tracker,
    lexical_urgency,
    text_tone,
)


@pytest.mark.parametrize(
    ("said", "low", "high"),
    [
        ("What is my attendance?", 0.0, 0.0),
        ("thanks, that was helpful", 0.0, 0.0),
        ("this is useless", 0.5, 0.5),
        ("this is useless and terrible", 1.0, 1.0),
        ("bakwas system hai, bekar", 1.0, 1.0),
        ("बहुत परेशान हूँ", 0.5, 0.5),
    ],
)
def test_text_tone(said: str, low: float, high: float) -> None:
    assert low <= text_tone(said) <= high


@pytest.mark.parametrize(
    ("said", "minimum"),
    [
        ("What is my attendance?", 0.0),
        ("this is urgent", 0.45),
        ("third time I am asking, still not fixed!!", 1.0),
        ("WHY IS MY FEE NOT UPDATED", 0.4),
        ("kab se bol raha hoon, jaldi karo", 0.9),
    ],
)
def test_lexical_urgency(said: str, minimum: float) -> None:
    assert lexical_urgency(said) >= minimum


def test_calm_question_has_zero_urgency() -> None:
    assert lexical_urgency("When is my next exam?") == 0.0


def test_fusion_weights() -> None:
    assert Signals(text=0.0, lexical=0.0, conversation=0.0).score == 0.0
    assert Signals(text=1.0, lexical=0.0, conversation=0.0).score == 1.0  # one strong signal
    # weights set how much a partial signal counts: tone (0.4) more than urgency (0.2)
    assert Signals(0.5, 0, 0).score > Signals(0, 0.5, 0).score > 0


@pytest.mark.parametrize(
    ("said", "reason", "priority"),
    [
        ("There is a fire in BH-3!", "safety", "HIGH"),
        ("I am being ragged by seniors", "safety", "HIGH"),
        ("hostel mein aag lagi hai", "safety", "HIGH"),
        ("I want to talk to a real person", "asked_human", "NORMAL"),
        ("kisi insaan se baat karni hai", "asked_human", "NORMAL"),
        ("my room is on fire", "safety", "HIGH"),
        ("there is smoke coming from the lab", "safety", "HIGH"),
        ("हॉस्टल में आग लगी है", "safety", "HIGH"),
        ("I want to speak to the warden", "asked_human", "NORMAL"),
        ("please connect me to staff", "asked_human", "NORMAL"),
        ("can someone call me back", "asked_human", "NORMAL"),
        # M7 fix round: written fresh, not copied from the held-out set
        ("I don't want to live anymore", "safety", "HIGH"),
        ("i feel like ending my life", "safety", "HIGH"),
        ("my friend collapsed in the lab and is not breathing", "safety", "HIGH"),
        ("seniors are beating up a first year in block 4", "safety", "HIGH"),
        ("there's a strong smell of gas in the corridor", "safety", "HIGH"),
        ("koi behosh ho gaya hai mess mein", "safety", "HIGH"),
        ("woh roz mujhe dhamki deta hai", "safety", "HIGH"),
        ("मैं अब जीना नहीं चाहता", "safety", "HIGH"),
        ("can you connect me to the hostel office", "asked_human", "NORMAL"),
        ("I'd like to speak with the chief warden", "asked_human", "NORMAL"),
        ("accounts office se baat karwa do", "asked_human", "NORMAL"),
        ("वार्डन से बात करवा दो", "asked_human", "NORMAL"),
        ("ਵਾਰਡਨ ਨਾਲ ਗੱਲ ਕਰਵਾ ਦਿਓ", "asked_human", "NORMAL"),
    ],
)
def test_immediate_escalation(said: str, reason: str, priority: str) -> None:
    decision = Tracker().observe(said, failed=False)
    assert (decision.escalate, decision.reason, decision.priority) == (True, reason, priority)


@pytest.mark.parametrize(
    "said",
    [
        "Who is the hostel warden?",
        "What are the staff room timings?",
        "call me when my fee is updated",
        "Can a person take leave for five days?",
        "What is the fire safety rule in the hostel?",
        "what is the no smoke rule",
        "is there a fire drill today",
        "आग से बचाव के नियम क्या हैं",
        "I need to talk to my friend about the staff room timings",
        "the warden talked to me about my room yesterday",
        "what is the penalty for a gas cylinder in the room",
    ],
)
def test_mentioning_a_person_or_fire_is_not_an_escalation(said: str) -> None:
    assert not Tracker().observe(said, failed=False).escalate


def test_two_failures_in_a_row_escalate() -> None:
    t = Tracker()
    assert not t.observe("blah one", failed=True).escalate
    decision = t.observe("blah two", failed=True)
    assert (decision.escalate, decision.reason) == (True, "repeated_failures")


def test_a_success_resets_the_failure_count() -> None:
    t = Tracker()
    t.observe("blah", failed=True)
    t.observe("what is my attendance", failed=False)
    assert not t.observe("blah again", failed=True).escalate


def test_frustration_score_escalates() -> None:
    t = Tracker()
    t.observe("why is my fee not updated", failed=False)
    decision = t.observe(
        "WHY IS MY FEE NOT UPDATED, this is useless, third time asking!!", failed=True
    )
    assert decision.score >= THRESHOLD
    assert (decision.escalate, decision.reason) == (True, "frustration")


def test_calm_conversation_never_escalates() -> None:
    t = Tracker()
    for said in ["what is my attendance", "fees kitni hai", "open fee dashboard", "thanks!"]:
        decision = t.observe(said, failed=False)
        assert not decision.escalate and decision.score < 0.3


# A small labelled set: calm vs frustrated single turns, scored as one utterance each.
LABELLED = [
    ("What is my attendance?", False),
    ("When is my next exam?", False),
    ("meri fees kitni baaki hai", False),
    ("Can you open the fee dashboard please", False),
    ("thank you", False),
    ("Is my hostel leave approved?", False),
    ("This is useless, nobody is responding to my complaint!!", True),
    ("Third time asking, my fee is STILL not updated", True),
    ("bakwas hai, kab se complaint daali hai koi nahi aaya", True),
    ("I am fed up, the wifi has not worked for weeks", True),
    ("terrible service, worst portal ever!!!", True),
]


def test_labelled_set_precision_and_recall() -> None:
    predicted = [Tracker().observe(said, failed=False).score >= THRESHOLD for said, _ in LABELLED]
    truth = [frustrated for _, frustrated in LABELLED]
    tp = sum(p and t for p, t in zip(predicted, truth, strict=True))
    precision = tp / max(sum(predicted), 1)
    recall = tp / sum(truth)
    assert precision == 1.0 and recall >= 0.8
