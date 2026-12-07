"""Which language a turn is in, and the session's sticky language (brief §8).

Per turn: Devanagari script -> Hindi; Gurmukhi -> Punjabi; Latin script with enough Hindi or
Punjabi function words -> Hinglish or Punjabi (romanised); otherwise English.

Sticky: the session language changes only after two consecutive turns in a new language, or
when the student asks for one ("Hindi mein bolo", "reply in English").
"""

import re
from dataclasses import dataclass
from typing import Literal

Lang = Literal["en", "hi", "hinglish", "pa"]

_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_GURMUKHI = re.compile(r"[਀-੿]")
_WORD = re.compile(r"[a-z']+")

# Function words that are common in romanised speech and rare in English sentences.
HINGLISH_MARKERS = frozenset(
    [
        "hai",
        "hain",
        "kya",
        "kitna",
        "kitni",
        "kitne",
        "mera",
        "meri",
        "mere",
        "mujhe",
        "mujhko",
        "kal",
        "aaj",
        "parso",
        "ki",
        "ka",
        "ke",
        "ko",
        "nahi",
        "nahin",
        "karo",
        "kar",
        "karna",
        "chahiye",
        "batao",
        "bata",
        "wala",
        "wali",
        "kaun",
        "kab",
        "kaha",
        "kahan",
        "aur",
        "bhi",
        "haan",
        "theek",
        "abhi",
        "mein",
        "hoga",
        "hogi",
        "tha",
        "thi",
        "baaki",
        "bacha",
        "bachi",
        # verbs and fillers that mark short Hinglish commands ("fee dashboard kholo")
        "kholo",
        "khol",
        "dikhao",
        "yaar",
        "na",
        "wala",
        "chahiye",
    ]
)
PUNJABI_MARKERS = frozenset(
    [
        "mainu",
        "menu",
        "tuhada",
        "tuhadi",
        "sanu",
        "kinne",
        "kinni",
        "kithe",
        "ki",
        "haal",
        "hega",
        "hegi",
        "aa",
        "di",
        "da",
        "de",
        "nu",
        "dasso",
        "daso",
        "karo",
        "ji",
        "chahida",
        "chahidi",
        "kadon",
        "kado",
        "mera",
        "meri",
    ]
)
# Words that also occur in English or Hinglish don't count as Punjabi evidence on their own.
_SHARED = frozenset(["ki", "karo", "ji", "mera", "meri"])

_ASK_LANG = (
    (re.compile(r"\b(hinglish|roman hindi)\b", re.I), "hinglish"),
    (re.compile(r"\b(hindi|हिंदी|हिन्दी)\b", re.I), "hi"),
    (re.compile(r"\b(punjabi|ਪੰਜਾਬੀ)\b", re.I), "pa"),
    (re.compile(r"\b(english|angrezi|ਅੰਗਰੇਜ਼ੀ|अंग्रेज़ी)\b", re.I), "en"),
)
_ASK_VERB = re.compile(r"\b(mein|me|vich|in)\b.*\b(bolo|baat|reply|answer|speak|talk)\b|"
                       r"\b(bolo|reply|answer|speak|talk)\b.*\b(in|mein|vich)\b", re.I)  # fmt: skip


def detect(text: str) -> Lang:
    if _GURMUKHI.search(text):
        return "pa"
    if _DEVANAGARI.search(text):
        return "hi"
    words = _WORD.findall(text.lower())
    if not words:
        return "en"
    punjabi = sum(w in PUNJABI_MARKERS and w not in _SHARED for w in words)
    hinglish = sum(w in HINGLISH_MARKERS for w in words)
    if punjabi >= 1 and punjabi >= hinglish / 2:
        return "pa"
    if hinglish >= 2 or (hinglish == 1 and len(words) <= 3):
        return "hinglish"
    return "en"


def requested_language(text: str) -> Lang | None:
    """'Hindi mein bolo' / 'reply in English' -> that language; else None."""
    if not _ASK_VERB.search(text):
        return None
    for pattern, lang in _ASK_LANG:
        if pattern.search(text):
            return lang  # type: ignore[return-value]
    return None


@dataclass
class SessionLanguage:
    """The language replies are given in, with the two-turn rule for switching."""

    current: Lang = "en"
    candidate: Lang | None = None

    def observe(self, text: str) -> Lang:
        if (asked := requested_language(text)) is not None:
            self.current, self.candidate = asked, None
            return self.current
        turn = detect(text)
        if turn == self.current:
            self.candidate = None
        elif turn == self.candidate:
            self.current, self.candidate = turn, None
        else:
            self.candidate = turn
        return self.current
