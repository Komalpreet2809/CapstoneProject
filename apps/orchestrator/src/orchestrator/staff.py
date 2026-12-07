"""Staff side: conversation log, escalation check after every turn, hand-off, live stream.

After each turn `StaffDesk.after_turn` records the turn, updates the frustration tracker and,
when it says so (brief rule 8), creates a hand-off package for staff: a 3-line summary, the
details the assistant extracted, the language, the frustration trace and a suggested next
action. Packages and conversations live in Redis; every change is also published on one
channel so the dashboard updates live (server-sent events).

Staff routes need the internal key: only the dashboard's server calls them. Student IDs are
sent whole here; the dashboard masks them for viewer accounts (rule 11).
"""

import asyncio
import json
import secrets
import time
from collections.abc import AsyncIterator
from dataclasses import asdict, dataclass, field
from typing import Any

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from voiceserve_sentiment.frustration import Decision, Tracker

CHANNEL = "voice:staff"
CONVERSATIONS = "voice:conversations"  # sorted set: session id -> last activity
ESCALATIONS = "voice:escalations"  # sorted set: escalation id -> created at
KEEP_SECONDS = 7 * 24 * 3600
MAX_TURNS = 30

# Turns where the assistant could not help: they feed the repeated-failure rule.
FAILED_TITLES = ("Couldn't load", "Page not found", "Request not found", "Which day?",
                 "Which page?", "Outside what I can do")  # fmt: skip

REASON_WORDS = {
    "safety": "Safety concern raised",
    "asked_human": "Student asked for a person",
    "repeated_failures": "Assistant could not help twice in a row",
    "frustration": "Student sounds frustrated",
}
TOPIC_WORDS = {
    "attendance": "attendance", "fees": "fees", "timetable": "timetable", "exams": "exams",
    "assignments": "assignments", "navigate": "finding a page", "request_status": "an RMS request",
    "leave_status": "hostel leave", "log_request": "logging a complaint",
    "apply_leave": "applying for leave", "policy": "university rules",
}  # fmt: skip


@dataclass
class Turn:
    at: float
    said: str
    reply: str
    intent: str
    language: str
    score: float
    failed: bool


@dataclass
class Conversation:
    session_id: str
    reg_no: str
    name: str
    language: str = "en"
    turns: list[Turn] = field(default_factory=list)
    tracker: Tracker = field(default_factory=Tracker)
    escalation_id: str | None = None

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False)

    @classmethod
    def from_json(cls, raw: str | bytes) -> "Conversation":
        data = json.loads(raw)
        data["turns"] = [Turn(**t) for t in data["turns"]]
        data["tracker"] = Tracker(**data["tracker"])
        return cls(**data)

    def summary(self) -> dict[str, Any]:
        last = self.turns[-1] if self.turns else None
        return {
            "session_id": self.session_id,
            "reg_no": self.reg_no,
            "name": self.name,
            "language": self.language,
            "turns": len(self.turns),
            "last_said": last.said if last else "",
            "last_intent": last.intent if last else "",
            "last_at": last.at if last else 0,
            "score": last.score if last else 0.0,
            "escalation_id": self.escalation_id,
        }


def suggested_action(reason: str, intents: list[str]) -> str:
    if reason == "safety":
        return "Call the student now and alert campus security or the warden."
    if reason == "asked_human":
        return "Call the student back; they asked to speak to a person."
    if "request_status" in intents or "log_request" in intents:
        return "Check the student's open RMS request with the department and update them."
    if "fees" in intents:
        return "Check the fee record with Accounts and confirm the dues to the student."
    if "attendance" in intents:
        return "Check the attendance record with the course teacher."
    return "Read the conversation and reply to the student; the assistant could not help."


def build_handoff(
    conv: Conversation, decision: Decision, entities: dict[str, Any]
) -> dict[str, Any]:
    intents = list(dict.fromkeys(t.intent for t in reversed(conv.turns)))
    topics = [TOPIC_WORDS[i] for i in intents if i in TOPIC_WORDS][:3]
    last = conv.turns[-1]
    assert decision.reason is not None
    return {
        "id": f"esc-{secrets.token_hex(5)}",
        "session_id": conv.session_id,
        "reg_no": conv.reg_no,
        "name": conv.name,
        "language": conv.language,
        "reason": decision.reason,
        "priority": decision.priority,
        "status": "OPEN",
        "created_at": time.time(),
        "summary": [
            f"{REASON_WORDS[decision.reason]} (frustration {decision.score:.2f}).",
            f"Asked about: {', '.join(topics) if topics else 'nothing the assistant recognised'}.",
            f"Last said: “{last.said[:160]}”",
        ],
        "entities": {k: v for k, v in entities.items() if v not in (None, "", [])},
        "trace": [round(t.score, 2) for t in conv.turns[-10:]],
        "suggested_action": suggested_action(decision.reason, intents),
    }


def _text(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


class StaffDesk:
    def __init__(self, redis: aioredis.Redis) -> None:
        self._redis = redis

    @staticmethod
    def _conv_key(session_id: str) -> str:
        return f"voice:conv:{session_id}"

    async def _publish(self, kind: str, payload: dict[str, Any]) -> None:
        await self._redis.publish(
            CHANNEL, json.dumps({"type": kind, **payload}, ensure_ascii=False)
        )

    async def conversation(self, session_id: str) -> Conversation | None:
        raw = await self._redis.get(self._conv_key(session_id))
        return Conversation.from_json(raw) if raw else None

    async def after_turn(
        self,
        *,
        session_id: str,
        reg_no: str,
        name: str,
        said: str,
        reply: str,
        intent: str,
        language: str,
        failed: bool,
        entities: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Record the turn; return a new hand-off package when this turn escalates."""
        conv = await self.conversation(session_id) or Conversation(session_id, reg_no, name)
        decision = conv.tracker.observe(said, failed)
        conv.language = language
        conv.turns.append(Turn(time.time(), said, reply, intent, language, decision.score, failed))
        conv.turns = conv.turns[-MAX_TURNS:]
        handoff = None
        # One hand-off per conversation, except a new safety concern, which always raises one.
        if decision.escalate and (conv.escalation_id is None or decision.reason == "safety"):
            handoff = build_handoff(conv, decision, entities)
            conv.escalation_id = handoff["id"]
            stored = json.dumps(handoff, ensure_ascii=False)
            await self._redis.set(f"voice:esc:{handoff['id']}", stored, ex=KEEP_SECONDS)
            await self._redis.zadd(ESCALATIONS, {handoff["id"]: handoff["created_at"]})
        await self._redis.set(self._conv_key(session_id), conv.to_json(), ex=KEEP_SECONDS)
        await self._redis.zadd(CONVERSATIONS, {session_id: time.time()})
        await self._publish("turn", conv.summary())
        if handoff:
            await self._publish("escalation", handoff)
        return handoff

    async def conversations(self, limit: int = 50) -> list[dict[str, Any]]:
        ids = await self._redis.zrevrange(CONVERSATIONS, 0, limit - 1)
        out = []
        for sid in ids:
            conv = await self.conversation(_text(sid))
            if conv:
                out.append(conv.summary())
        return out

    async def escalations(self, limit: int = 50) -> list[dict[str, Any]]:
        ids = await self._redis.zrevrange(ESCALATIONS, 0, limit - 1)
        out = []
        for eid in ids:
            raw = await self._redis.get(f"voice:esc:{_text(eid)}")
            if raw:
                out.append(json.loads(raw))
        return out

    async def acknowledge(self, escalation_id: str, by: str) -> dict[str, Any] | None:
        key = f"voice:esc:{escalation_id}"
        raw = await self._redis.get(key)
        if raw is None:
            return None
        esc: dict[str, Any] = json.loads(raw)
        esc.update(status="ACKNOWLEDGED", acknowledged_by=by, acknowledged_at=time.time())
        await self._redis.set(key, json.dumps(esc, ensure_ascii=False), ex=KEEP_SECONDS)
        await self._publish("escalation", esc)
        return esc


def staff_router(require_internal_key: Any) -> APIRouter:
    router = APIRouter(
        prefix="/staff", tags=["staff"], dependencies=[Depends(require_internal_key)]
    )

    def desk(request: Request) -> StaffDesk:
        staff: StaffDesk = request.app.state.staff
        return staff

    @router.get("/conversations")
    async def conversations(request: Request) -> list[dict[str, Any]]:
        return await desk(request).conversations()

    @router.get("/conversations/{session_id}")
    async def conversation(session_id: str, request: Request) -> dict[str, Any]:
        conv = await desk(request).conversation(session_id)
        if conv is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown conversation")
        return {**conv.summary(), "history": [asdict(t) for t in conv.turns]}

    @router.get("/escalations")
    async def escalations(request: Request) -> list[dict[str, Any]]:
        return await desk(request).escalations()

    @router.post("/escalations/{escalation_id}/ack")
    async def acknowledge(
        escalation_id: str, request: Request, by: str = "staff"
    ) -> dict[str, Any]:
        esc = await desk(request).acknowledge(escalation_id, by[:40])
        if esc is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown escalation")
        return esc

    @router.get("/stream")
    async def stream(request: Request) -> StreamingResponse:
        redis: aioredis.Redis = request.app.state.redis

        async def events() -> AsyncIterator[bytes]:
            pubsub = redis.pubsub()
            await pubsub.subscribe(CHANNEL)
            try:
                yield b": connected\n\n"
                while not await request.is_disconnected():
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=15)
                    if message is None:
                        yield b": keep-alive\n\n"
                        continue
                    data = message["data"]
                    text = data.decode() if isinstance(data, bytes) else str(data)
                    yield f"data: {text}\n\n".encode()
            except asyncio.CancelledError:
                pass
            finally:
                await pubsub.unsubscribe(CHANNEL)
                await pubsub.aclose()  # type: ignore[no-untyped-call]

        return StreamingResponse(events(), media_type="text/event-stream")

    return router
