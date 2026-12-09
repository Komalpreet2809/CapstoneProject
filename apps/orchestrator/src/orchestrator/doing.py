"""Graph nodes for Do: start a request, read it back, and write it only on a clear yes.

Flow (brief §6.4: domain node -> confirm -> execute -> respond):
- `start_ticket` / `start_leave` build the request from what was said and either ask for a
  missing detail or read it back. Nothing is written.
- `resume` handles the next turn while an action is pending: a missing detail, or the answer
  to the read-back. Only "yes" executes; "no" cancels; "change" starts over; anything else is
  not a yes (rule 2) and is asked once more, then the action is dropped.
- Execute sends the action's fixed idempotency key (rule 3). When a similar request is already
  open (rule 7), adding what was said to it as a note is offered instead, with its own yes.
  The notes API has no idempotency key, so a failed note is reported, never retried.

The pending action travels in the graph state as `pending`; the API stores whatever the turn
leaves there (None clears it).
"""

import logging
from typing import Any

from orchestrator import replies
from orchestrator.actions import (
    CATEGORY_LABEL,
    PendingAction,
    complaint_from,
    fill_leave,
    fill_location,
    leave_from,
)
from orchestrator.confirm import parse_confirmation
from orchestrator.dates import campus_now
from orchestrator.intent import Classifier, Intent
from orchestrator.ums import MiniUms, UmsUnauthorized, UmsUnavailable
from voiceserve_language.detect import detect
from voiceserve_language.working_form import to_working_form

log = logging.getLogger(__name__)
Node = dict[str, Any]


def _readback(action: PendingAction) -> replies.Reply:
    if action.kind == "ticket":
        return replies.ticket_readback(action.args, CATEGORY_LABEL[action.args["category"]])
    return replies.leave_readback(action.args, campus_now().date())


# Intents that mean the student has moved on to something else while a read-back waits.
_OTHER_QUESTIONS = frozenset({
    "navigate", "request_status", "leave_status", "attendance", "fees", "timetable", "exams",
    "assignments", "help",
})  # fmt: skip


def make_do_nodes(ums: MiniUms, classifier: Classifier) -> dict[str, Any]:
    async def start_ticket(state: dict[str, Any]) -> Node:
        try:
            profile = await ums.profile(state["api_token"])
        except UmsUnauthorized:
            return {"reply": replies.session_ended(), "pending": None}
        except UmsUnavailable:
            return {"reply": replies.data_unavailable("profile"), "pending": None}
        args, missing = complaint_from(state["text"], profile)
        action = PendingAction(kind="ticket", args=args)
        if missing:
            action.stage, action.missing = "slot", missing
            return {"reply": replies.ask_slot(missing), "pending": action}
        return {"reply": _readback(action), "pending": action}

    async def start_leave(state: dict[str, Any]) -> Node:
        args, missing = leave_from(state["text"], campus_now().date())
        action = PendingAction(kind="leave", args=args)
        if missing:
            action.stage, action.missing = "slot", missing
            return {"reply": replies.ask_slot(missing), "pending": action}
        return {"reply": _readback(action), "pending": action}

    async def add_note(token: str, action: PendingAction) -> Node:
        assert action.similar is not None
        try:
            status, result = await ums.add_note(
                token, action.similar["number"], action.args["description"]
            )
        except UmsUnauthorized:
            return {"reply": replies.session_ended(), "pending": None}
        except UmsUnavailable:
            # Not kept pending: notes have no idempotency key, so a second yes could add it twice.
            log.warning("note write failed")
            return {"reply": replies.note_unconfirmed(), "pending": None}
        if status == 200:
            log.info("note added")
            return {"reply": replies.note_added(result), "pending": None}
        detail = result.get("detail") or "the note was not accepted"
        return {"reply": replies.write_refused(str(detail), "ticket"), "pending": None}

    async def execute(state: dict[str, Any], action: PendingAction) -> Node:
        token = state["api_token"]
        if action.stage == "duplicate":
            return await add_note(token, action)
        try:
            if action.kind == "ticket":
                body = dict(action.args, declaration_version=await ums.declaration_version())
                status, result = await ums.create_ticket(token, body, action.key)
            else:
                status, result = await ums.apply_leave(token, action.args, action.key)
        except UmsUnauthorized:
            return {"reply": replies.session_ended(), "pending": None}
        except UmsUnavailable:
            # Kept pending with the same key: saying yes again cannot create a duplicate.
            log.warning("write failed", extra={"kind": action.kind})
            return {"reply": replies.data_unavailable("requests"), "pending": action}
        if action.kind == "ticket" and status == 409 and "similar" in result:
            action.stage, action.similar = "duplicate", result["similar"]
            reply = replies.duplicate_offer(result["similar"], action.args["description"])
            return {"reply": reply, "pending": action}
        if status in (200, 201):
            log.info("write confirmed", extra={"kind": action.kind, "replayed": status == 200})
            if action.kind == "ticket":
                return {"reply": replies.ticket_created(result), "pending": None}
            return {
                "reply": replies.leave_applied(result, campus_now().date()),
                "pending": None,
            }
        detail = result.get("detail")
        if isinstance(detail, list):  # validation errors: the first message is enough
            detail = detail[0].get("msg", "the details were not accepted") if detail else None
        return {
            "reply": replies.write_refused(
                str(detail or "the request was not accepted").removeprefix("Value error, "),
                action.kind,
            ),
            "pending": None,
        }

    async def resume(state: dict[str, Any]) -> Node:
        action: PendingAction = state["pending"]
        said = state["text"]  # resume runs before classify: this is exactly what was said
        language = detect(said)
        # Details (dates, room) are read from the English working form; yes/no from the words
        # as said, because the confirmation parser knows "haan", "theek hai", "nahi".
        text = said if language == "en" else to_working_form(said)
        intent = Intent(intent="log_request" if action.kind == "ticket" else "apply_leave")
        if action.stage == "slot":
            if action.kind == "ticket":
                if action.missing == "location" and not fill_location(action.args, text):
                    return {
                        "reply": replies.ask_slot("location"),
                        "pending": action,
                        "intent": intent,
                    }
                if action.missing == "description":
                    action.args["description"] = text.strip()[:500]
                    action.args["title"] = action.args["description"][:60]
            else:
                missing = fill_leave(
                    action.args, action.missing or "dates", text, campus_now().date()
                )
                if missing:
                    action.missing = missing
                    return {"reply": replies.ask_slot(missing), "pending": action, "intent": intent}
            action.stage, action.missing = "confirm", None
            return {"reply": _readback(action), "pending": action, "intent": intent}

        answer = parse_confirmation(said)
        if answer == "yes":
            return {**await execute(state, action), "intent": intent}
        if answer == "no":
            return {"reply": replies.cancelled(action.kind), "pending": None, "intent": intent}
        if answer == "change":
            return {"reply": replies.change_request(action.kind), "pending": None, "intent": intent}
        # Not a yes/no but clearly another question ("what's my attendance?"): drop the pending
        # action, write nothing, and answer the new question (the graph reroutes to classify).
        try:
            other = await classifier.classify(text)
        except Exception:  # a failed classification must never turn into a yes
            other = Intent(intent="out_of_scope")
        if other.intent in _OTHER_QUESTIONS:
            log.info("pending action dropped for a new question", extra={"kind": action.kind})
            return {"pending": None, "reroute": True}
        if action.reasks >= 1:  # asked twice without a clear answer: drop it, write nothing
            return {"reply": replies.cancelled(action.kind), "pending": None, "intent": intent}
        action.reasks += 1
        return {"reply": replies.not_confirmed(), "pending": action, "intent": intent}

    return {"log_request": start_ticket, "apply_leave": start_leave, "resume": resume}
