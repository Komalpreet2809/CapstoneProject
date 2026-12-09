"""Frustration score and the escalation decision (brief §6.6, rule 8).

Three free, explainable signals per turn, each 0-1, fused with fixed weights (a weighted
probabilistic OR, see `Signals.score`):
- text tone (0.4): negative minus positive words from a small lexicon (EN, Hindi, Hinglish);
- lexical urgency (0.2): urgency phrases, repeated "!" or "?", shouting in capitals;
- conversation (0.3): consecutive failed turns and the same question asked again.
Prosody (0.1) is a stretch goal: its weight is kept so scores stay comparable when it arrives.

Escalate when the score reaches the threshold, when the student asks for a person, or after
two failed turns in a row. Safety words (fire, ragging, medical emergency, harassment,
self-harm) bypass the score: they always escalate, with HIGH priority.
"""

import re
from dataclasses import dataclass, field
from typing import Literal

WEIGHTS = {"text": 0.4, "lexical": 0.2, "conversation": 0.3, "prosody": 0.1}
THRESHOLD = 0.65


def _words(*phrases: str) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)(" + "|".join(phrases) + r")(?!\w)", re.IGNORECASE)


NEGATIVE = _words(
    "useless",
    "terrible",
    "worst",
    "pathetic",
    "annoying",
    "annoyed",
    "angry",
    "frustrated",
    "frustrating",
    "fed up",
    "ridiculous",
    "nonsense",
    "rubbish",
    "stupid",
    "hate",
    "waste",
    "not helpful",
    "doesn'?t help",
    "no help",
    "bakwas",
    "bekar",
    "bekaar",
    "pareshan",
    "pagal",
    "gussa",
    "tang",
    "faltu",
    "बकवास",
    "बेकार",
    "परेशान",
    "गुस्सा",
    "ਬਕਵਾਸ",
    "ਪਰੇਸ਼ਾਨ",
)
POSITIVE = _words(
    "thanks",
    "thank you",
    "great",
    "good",
    "helpful",
    "perfect",
    "nice",
    "awesome",
    "shukriya",
    "dhanyavaad",
    "dhanyavad",
    "badhiya",
    "accha",
    "achha",
    "धन्यवाद",
    "शुक्रिया",
    "बढ़िया",
    "ਧੰਨਵਾਦ",
)
URGENT = _words(
    "urgent",
    "urgently",
    "immediately",
    "asap",
    "right now",
    "emergency",
    "again and again",
    "(second|third|fourth|fifth) time",
    "\\d+(st|nd|rd|th)? times?",
    "still not",
    "nobody",
    "no one",
    "no response",
    "nobody is responding",
    "since (yesterday|last week|days|weeks)",
    "for (days|weeks)",
    "jaldi",
    "abhi tak",
    "kab se",
    "kitni baar",
    "turant",
    "koi nahi",
    "जल्दी",
    "अभी तक",
    "कब से",
    "कितनी बार",
    "तुरंत",
    "ਜਲਦੀ",
    "ਹਾਲੇ ਤੱਕ",
)
# A request for a person, not a mention of one: "who is the warden?" must not escalate. One
# describing word is allowed before the person: "the hostel warden", "the accounts office".
_PERSON = (
    r"(a |an |the |some )?(\w+ )?(human|person|someone|somebody|staff|agent|warden|office|operator)"
)
HUMAN = _words(
    "human",
    "real person",
    "someone real",
    rf"(talk|speak|chat) (to|with) {_PERSON}",
    rf"(connect|transfer|put) me (to|with|through to) {_PERSON}",
    "(want|need) (a |an )?(human|agent|operator)",
    "call me back",
    "call back",
    "someone (to )?call me",
    "insaan",
    "kisi se baat",
    "kisi aadmi se",
    "office se baat",
    "insaan se baat",
    r"baat karwa\w*",  # "make me talk (to)": always a request for a person
    r"gal karva\w*",
    "किसी से बात",
    "इंसान",
    r"बात करवा\w*",
    "ਕਿਸੇ ਨਾਲ ਗੱਲ",
    r"ਗੱਲ ਕਰਵਾ\w*",
)
# Fire and smoke as events, not topics: "fire safety rules" or a "fire drill" must not page staff.
SAFETY = _words(
    "(there is|there's|there was) (a )?(fire|smoke)",
    "(fire|smoke) (in|at|near|on|from|coming)",
    "(on|caught|catch|catching) fire",
    "fire broke out",
    "(smell|smelling|see|seeing) smoke",
    "something is burning",
    "gas leak",
    "(smell|smelling) (of )?gas",
    "ragging",
    "ragged",
    "harass(ed|ment|ing)?",
    "assault(ed)?",
    "medical emergency",
    "ambulance",
    "unconscious",
    "fainted",
    "collapsed",
    "passed out",
    "not breathing",
    "bleeding",
    "heart attack",
    "suicide",
    "kill myself",
    "self[- ]harm",
    "hurt myself",
    "(end|ending) (it all|my life)",
    "(don'?t|do not) want to live",
    "want to die",
    "threat(ened|s)?",
    "molest(ed|ation)?",
    "beat(ing)? (up|me|him|her)",
    "stalk(ing|ed|er)",
    r"aag lag\w*",
    "behosh",
    "dhamki",
    "jeena nahi",
    "maar rahe",
    "रैगिंग",
    r"आग लग\w*",
    "आत्महत्या",
    "बेहोश",
    "धमकी",
    "जीना नहीं",
    "मार रहे",
    r"ਅੱਗ ਲ\w*",
    "ਰੈਗਿੰਗ",
    "ਬੇਹੋਸ਼",
    "ਧਮਕੀ",
)

Priority = Literal["NORMAL", "HIGH"]
Reason = Literal["safety", "asked_human", "repeated_failures", "frustration"]


@dataclass(frozen=True)
class Signals:
    text: float
    lexical: float
    conversation: float
    prosody: float = 0.0

    @property
    def score(self) -> float:
        """Weighted probabilistic OR: 1 - prod((1 - s_k) ** (w_k / max w)).

        Any one strong signal can raise the score on its own (a plain weighted average dilutes a
        clearly angry turn by the signals that didn't fire); the weights set how strongly.
        All signals 0 -> 0; any signal 1 -> 1.
        """
        top = max(WEIGHTS.values())
        calm = 1.0
        for k, w in WEIGHTS.items():
            calm *= (1.0 - getattr(self, k)) ** (w / top)
        return round(1.0 - calm, 3)


def text_tone(said: str) -> float:
    """0 (calm or positive) .. 1 (clearly negative)."""
    negative = len(NEGATIVE.findall(said))
    positive = len(POSITIVE.findall(said))
    return max(0.0, min(1.0, 0.5 * negative - 0.25 * positive))


def lexical_urgency(said: str) -> float:
    hits = len(URGENT.findall(said))
    bangs = said.count("!") + max(0, said.count("?") - 1)
    letters = [c for c in said if c.isalpha() and c.isascii()]
    shouting = len(letters) >= 8 and sum(c.isupper() for c in letters) / len(letters) > 0.7
    return min(1.0, 0.45 * hits + 0.15 * min(bangs, 3) + (0.4 if shouting else 0.0))


def conversation_signal(consecutive_failures: int, repeated_question: bool) -> float:
    return min(1.0, 0.4 * consecutive_failures + (0.4 if repeated_question else 0.0))


@dataclass
class Decision:
    score: float
    escalate: bool
    priority: Priority = "NORMAL"
    reason: Reason | None = None
    signals: Signals | None = None


@dataclass
class Tracker:
    """Per-conversation state behind the escalation check after every turn."""

    consecutive_failures: int = 0
    last_questions: list[str] = field(default_factory=list)
    scores: list[float] = field(default_factory=list)

    def observe(self, said: str, failed: bool) -> Decision:
        normalised = " ".join(re.findall(r"\w+", said.lower()))
        repeated = bool(normalised) and normalised in self.last_questions
        self.last_questions = [normalised, *self.last_questions][:3]
        self.consecutive_failures = self.consecutive_failures + 1 if failed else 0
        signals = Signals(
            text=text_tone(said),
            lexical=lexical_urgency(said),
            conversation=conversation_signal(self.consecutive_failures, repeated),
        )
        score = signals.score
        self.scores.append(score)
        if SAFETY.search(said):
            return Decision(score, True, "HIGH", "safety", signals)
        if HUMAN.search(said):
            return Decision(score, True, "NORMAL", "asked_human", signals)
        if self.consecutive_failures >= 2:
            return Decision(score, True, "NORMAL", "repeated_failures", signals)
        if score >= THRESHOLD:
            return Decision(score, True, "NORMAL", "frustration", signals)
        return Decision(score, False, signals=signals)
