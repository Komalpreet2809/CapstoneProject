"""Do: turn what the student said into a request, hold it for confirmation, then write it.

Nothing is written until the student says yes to a read-back (rule 2). Between turns the
pending action lives in Redis next to the voice session, with a fixed idempotency key, so a
retried "yes" can never create a second request (rule 3).

Details are extracted in code, not by a model: the category from what is broken, the location
from what was said or else the student's own hostel room (the read-back lets them correct it),
leave dates through the same date parser as the timetable.
"""

import json
import re
import secrets
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Any, Literal

import redis.asyncio as aioredis

from orchestrator.dates import WEEKDAYS, resolve_day

Kind = Literal["ticket", "leave"]
Stage = Literal["slot", "confirm", "duplicate"]


@dataclass
class PendingAction:
    kind: Kind
    args: dict[str, Any]
    stage: Stage = "confirm"
    missing: str | None = None  # the slot being asked for, when stage == "slot"
    key: str = field(default_factory=lambda: f"voice-{secrets.token_urlsafe(16)}")
    similar: dict[str, Any] | None = None  # the open request offered instead (duplicate check)
    reasks: int = 0  # unclear answers so far


class PendingStore:
    """One pending action per voice session, for 10 minutes."""

    TTL = 600

    def __init__(self, redis: aioredis.Redis) -> None:
        self._redis = redis

    @staticmethod
    def _key(session_id: str) -> str:
        return f"voice:pending:{session_id}"

    async def get(self, session_id: str) -> PendingAction | None:
        raw = await self._redis.get(self._key(session_id))
        return PendingAction(**json.loads(raw)) if raw else None

    async def put(self, session_id: str, action: PendingAction) -> None:
        await self._redis.set(self._key(session_id), json.dumps(asdict(action)), ex=self.TTL)

    async def clear(self, session_id: str) -> None:
        await self._redis.delete(self._key(session_id))


# --- complaints -------------------------------------------------------------------------------

# (what the student mentions) -> (category, sub-category); first match wins.
_PROBLEMS: tuple[tuple[re.Pattern[str], str, str], ...] = tuple(
    (re.compile(rf"\b({words})\b", re.IGNORECASE), cat, sub)
    for words, cat, sub in (
        (r"wi-?fi|internet|network|signal", "IT", "Wi-Fi"),
        (r"lan|ethernet|cable port", "IT", "LAN Port"),
        (r"ums (app|login)|can'?t log ?in|login", "IT", "UMS Login"),
        (r"email|mail id", "IT", "University Email"),
        (r"software|install", "IT", "Software Installation"),
        (r"fan|light|tube ?light|bulb|switch|socket|plug|power|electric(ity|al)?|ac|"
         r"geyser|heater", "HOSTEL", "Electrical"),
        (r"tap|leak(ing|age)?|drain|washroom|toilet|bathroom|flush|pipe|water", "HOSTEL",
         "Plumbing"),
        (r"cooler|water cooler|drinking water", "HOSTEL", "Water Cooler"),
        (r"door|lock|cupboard|almirah|window|hinge|latch", "HOSTEL", "Carpentry"),
        (r"chair|table|bed|mattress|furniture", "HOSTEL", "Furniture"),
        (r"clean(ing)?|dirty|garbage|dust|sweep", "HOSTEL", "Housekeeping"),
        (r"cockroach(es)?|pests?|insects?|rats?|mosquito(es)?|bugs?", "HOSTEL", "Pest Control"),
        (r"marks?|grades?", "ACADEMIC", "Marks Discrepancy"),
        (r"attendance", "ACADEMIC", "Attendance Discrepancy"),
        (r"clash", "ACADEMIC", "Timetable Clash"),
        (r"result", "EXAMINATION", "Result Discrepancy"),
        (r"admit card|hall ticket", "EXAMINATION", "Admit Card"),
        (r"refund", "FEE", "Refund"),
        (r"receipt", "FEE", "Fee Receipt"),
        (r"scholarship", "FEE", "Scholarship"),
        (r"fee|payment|paid", "FEE", "Payment Not Updated"),
        (r"library|book|fine", "LIBRARY", "Account Issue"),
        (r"bus|transport|route|driver", "TRANSPORT", "Route or Timing"),
    )
)  # fmt: skip
NEEDS_LOCATION = {"HOSTEL", "IT"}
CATEGORY_LABEL = {
    "HOSTEL": "Hostel", "IT": "IT Services", "ACADEMIC": "Academic",
    "EXAMINATION": "Examination", "FEE": "Fee and Accounts", "LIBRARY": "Library",
    "TRANSPORT": "Transport", "OTHER": "Other",
}  # fmt: skip

_BLOCK = re.compile(r"\b(?:(b|g)h|(boys|girls)\s+hostel)\s*-?\s*(\d{1,2})\b", re.IGNORECASE)
_ACADEMIC_BLOCK = re.compile(r"\bblock\s*(?:no\.?|number)?\s*([a-z]?\d{1,2}|[a-z])\b", re.I)
_ROOM = re.compile(r"\broom\s*(?:no\.?|number)?\s*(\d{2,4})\b|\b(\d{3})\b", re.IGNORECASE)
_LEAD_IN = re.compile(
    r"^\s*(?:please\s+)?(?:can you\s+|could you\s+|i want to\s+|i'd like to\s+)?"
    r"(?:log|raise|file|register|lodge|make|create|submit)\s+(?:a\s+|an\s+)?"
    r"(?:new\s+)?(?:rms\s+)?(?:complaint|request|ticket)\s*(?:about|for|regarding|that|:|,)?\s*",
    re.IGNORECASE,
)


def block_from(text: str) -> str | None:
    """'BH 3' / 'boys hostel 3' / 'GH-1' -> 'BH-3' / 'GH-1'; 'block 34' -> 'Block 34'."""
    match = _BLOCK.search(text)
    if not match:
        academic = _ACADEMIC_BLOCK.search(text)
        return f"Block {academic.group(1).upper()}" if academic else None
    letter = (match.group(1) or match.group(2) or "")[0].upper()
    return f"{letter}H-{int(match.group(3))}"


def room_from(text: str) -> str | None:
    match = _ROOM.search(text)
    return (match.group(1) or match.group(2)) if match else None


def complaint_from(text: str, profile: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
    """Build an RMS request from the student's words; return (args, missing slot or None)."""
    category, sub = "OTHER", "General Query"
    for pattern, cat, sc in _PROBLEMS:
        if pattern.search(text):
            category, sub = cat, sc
            break
    description = _LEAD_IN.sub("", text).strip().rstrip(".!?") or text.strip()
    description = description[0].upper() + description[1:] if description else description
    if len(description) < 10:
        description = f"{sub}: {description}".strip(": ")
    title = description if len(description) <= 60 else description[:57].rstrip() + "..."
    args: dict[str, Any] = {
        "category": category,
        "sub_category": sub,
        "title": title,
        "description": description[:500],
        "channel": "voice",
    }
    if category in NEEDS_LOCATION:
        args["block"] = block_from(text) or profile.get("hostel_block")
        args["room"] = room_from(text) or profile.get("room")
        if not (args["block"] and args["room"]):
            return args, "location"
    if len(description) < 10:
        return args, "description"
    return args, None


def fill_location(args: dict[str, Any], text: str) -> bool:
    block, room = block_from(text), room_from(text)
    if block:
        args["block"] = block
    if room:
        args["room"] = room
    return bool(args.get("block") and args.get("room"))  # never guessed: asked again if missing


# --- hostel leave ------------------------------------------------------------------------------

_SPAN = re.compile(
    r"\bfrom\s+(.+?)\s+(?:to|till|until)\s+(.+?)(?=\s+(?:because|since|as|for|due to)\b|[.,!?]|$)",
    re.IGNORECASE,
)
_ONE_DAY = re.compile(
    r"\b(?:on|for)\s+((?:next\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
    r"tomorrow|day after tomorrow)\b|\b(tomorrow|day after tomorrow)\b",
    re.IGNORECASE,
)
_REASON = re.compile(r"\b(?:because(?:\s+of)?|since|due to|reason is|as)\s+(.{4,})$", re.IGNORECASE)


def leave_from(text: str, today: date) -> tuple[dict[str, Any], str | None]:
    args: dict[str, Any] = {"channel": "voice"}
    if span := _SPAN.search(text):
        try:
            start = resolve_day(span.group(1), today)
            end = resolve_day(span.group(2), today)
            # "from next Friday to next Sunday": the end weekday is the one after the start.
            while end < start and span.group(2).strip().lower().split()[-1] in WEEKDAYS:
                end += timedelta(days=7)
            args["from_date"], args["to_date"] = start.isoformat(), end.isoformat()
        except ValueError:
            args.pop("from_date", None)
    elif one := _ONE_DAY.search(text):
        try:
            day = resolve_day(one.group(1) or one.group(2), today).isoformat()
            args["from_date"] = args["to_date"] = day
        except ValueError:
            pass
    if reason := _REASON.search(text):
        args["reason"] = reason.group(1).strip().rstrip(".!?")
    if "from_date" not in args:
        return args, "dates"
    if not args.get("reason"):
        return args, "reason"
    return args, None


def fill_leave(args: dict[str, Any], slot: str, text: str, today: date) -> str | None:
    """Fill the slot that was asked for; return the next missing slot, or None."""
    if slot == "dates":
        found, _ = leave_from(text, today)
        if "from_date" not in found:
            return "dates"
        args["from_date"], args["to_date"] = found["from_date"], found["to_date"]
        if found.get("reason"):
            args["reason"] = found["reason"]
    elif slot == "reason":
        reason = text.strip().rstrip(".!?")
        if len(reason) < 5:
            return "reason"
        args["reason"] = reason[0].upper() + reason[1:]
    if "from_date" not in args:
        return "dates"
    return None if args.get("reason") else "reason"
