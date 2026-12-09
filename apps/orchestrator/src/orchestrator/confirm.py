"""Confirmation parser for read-backs (brief rule 2: every write needs an explicit yes).

Returns "yes", "no", "change", or None. None means not confirmed: anything unclear, mixed
("yes... no wait"), or empty is never treated as a yes. English, Hindi and Punjabi yes/no
words in Latin script are covered; more languages arrive in M5.
"""

import re
from typing import Literal

Answer = Literal["yes", "no", "change"]

_YES = (
    r"yes|yeah|yep|yup|ya|sure|confirm(ed)?|go ahead|do it|ok(ay)?|correct|right|"
    r"please do|haan?|ha|han ji|haanji|ji|ji haan|bilkul|theek hai|thik hai|ho jaye|kar do|"
    r"hanji|haa ji"
)
_NO = r"no|nope|nah|cancel|stop|don'?t|do not|never mind|nahi|nahin|na|mat karo|rehne do|nai"
_CHANGE = r"change|edit|wrong|wait|actually|modify|not (that|this)|galat"

_YES_RE = re.compile(rf"\b({_YES})\b", re.IGNORECASE)
_NO_RE = re.compile(rf"\b({_NO})\b", re.IGNORECASE)
_CHANGE_RE = re.compile(rf"\b({_CHANGE})\b", re.IGNORECASE)
# "not sure", "not really sure", "not right now": a yes word under "not" is not a yes.
_NEGATED_YES_RE = re.compile(rf"\bnot\s+(\w+\s+)?({_YES})\b", re.IGNORECASE)


def parse_confirmation(text: str | None) -> Answer | None:
    if not text or not text.strip():
        return None  # silence is never a yes
    said_change = bool(_CHANGE_RE.search(text))
    said_no = bool(_NO_RE.search(text))
    said_yes = bool(_YES_RE.search(text))
    if said_change:
        return "change"
    if _NEGATED_YES_RE.search(text):
        return None  # hedged: ask again
    if said_yes and said_no:
        return None  # mixed: ask again
    if said_no:
        return "no"
    if said_yes:
        return "yes"
    return None
