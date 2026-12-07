"""The agent as a LangGraph state graph (brief §6.4).

classify -> one domain node per feature -> reply; every other intent gets a short templated
answer. Do (log a request, apply for leave) reads back and waits: while an action is pending,
the next turn goes to `resume` instead of classify (doing.py). The escalation check after each
node arrives in M6.
"""

import logging
from collections.abc import Awaitable, Callable
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from orchestrator import replies
from orchestrator.actions import PendingAction
from orchestrator.courses import match_course
from orchestrator.dates import NOW, campus_now, resolve_after, resolve_day
from orchestrator.doing import make_do_nodes
from orchestrator.intent import Classifier, Intent, ReplayMiss
from orchestrator.navigation import MenuEntry, entries_from_catalogue, match_page
from orchestrator.replies import Reply
from orchestrator.ums import MiniUms, UmsNotFound, UmsUnauthorized, UmsUnavailable
from voiceserve_language.detect import detect
from voiceserve_language.working_form import to_working_form
from voiceserve_rag.rulebook import Rulebook

log = logging.getLogger(__name__)

# Intents with their own domain node; everything else gets a templated answer from `other`.
ASK_NODES = (
    "policy",
    "log_request",
    "apply_leave",
    "navigate",
    "request_status",
    "leave_status",
    "attendance",
    "fees",
    "timetable",
    "exams",
    "assignments",
)


class TurnState(TypedDict, total=False):
    text: str  # the English working form the rules and domain nodes read
    said: str  # exactly what the student said (confirmation answers are read from this)
    language: str  # this turn's detected language (en, hi, hinglish, pa)
    api_token: str
    first_name: str
    page_id: str | None
    intent: Intent
    reply: Reply
    pending: PendingAction | None  # a Do action waiting for details or a yes (doing.py)
    reroute: bool  # resume dropped the action for a new question: classify this turn


def build_graph(classifier: Classifier, ums: MiniUms) -> Any:
    async def classify(state: TurnState) -> dict[str, Any]:
        said = state["text"]
        language = detect(said)
        text = said if language == "en" else to_working_form(said)
        try:
            intent = await classifier.classify(text)
        except ReplayMiss:
            log.warning("no replay recording for this utterance")
            intent = Intent(intent="out_of_scope")
        log.info(
            "classified",
            extra={"intent": intent.intent, "classifier": classifier.name, "language": language},
        )
        return {"intent": intent, "text": text, "said": said, "language": language}

    def route(state: TurnState) -> str:
        name = state["intent"].intent
        return name if name in ASK_NODES else "other"

    async def lookup(
        state: TurnState, what: str, link: dict[str, str], call: Callable[[], Awaitable[Any]]
    ) -> tuple[Any, Reply | None]:
        """Run one API call; on failure return the reply that says so (rule 5)."""
        try:
            return await call(), None
        except UmsUnauthorized:
            return None, replies.session_ended()
        except (UmsUnavailable, UmsNotFound):  # rule 5: say we couldn't get it, never guess
            log.warning("lookup failed", extra={"feature": what})
            return None, replies.data_unavailable(what, link)

    rulebook = Rulebook()

    async def policy(state: TurnState) -> dict[str, Any]:
        answer = rulebook.answer(state["text"])
        if answer is not None:
            log.info("rulebook answer", extra={"section": answer.section.citation,
                                               "score": answer.score})  # fmt: skip
            return {"reply": replies.policy_answer(answer)}
        # Not sure: say so, and offer to ask the office through RMS (same confirm-before-write).
        question = (state.get("said") or state["text"]).strip()
        description = question if len(question) >= 10 else f"Question about the rules: {question}"
        action = PendingAction(
            kind="ticket",
            args={
                "category": "OTHER",
                "sub_category": "General Query",
                "title": description[:60],
                "description": description[:500],
                "channel": "voice",
            },
        )
        return {"reply": replies.policy_unsure(), "pending": action}

    menu: list[MenuEntry] = []  # loaded once, on the first navigate request

    async def navigate(state: TurnState) -> dict[str, Any]:
        if not menu:
            try:
                menu.extend(entries_from_catalogue(await ums.menu()))
            except UmsUnavailable:
                log.warning("menu catalogue unavailable")
                return {
                    "reply": replies.data_unavailable("portal menu", {"href": "/", "label": "Home"})
                }
        said = state["intent"].target or ""
        match = match_page(said, menu)
        if match.entry is not None:
            if match.entry.href.split("?")[0] == (state.get("page_id") or "").split("?")[0]:
                return {"reply": replies.already_here(match.entry)}
            return {"reply": replies.navigate(match.entry)}
        if match.ambiguous:
            return {"reply": replies.page_ambiguous(match)}
        return {"reply": replies.page_not_found(said)}

    async def request_status(state: TurnState) -> dict[str, Any]:
        token, number = state["api_token"], state["intent"].number
        try:
            found = await (ums.ticket(token, number) if number else ums.latest_ticket(token))
            if found is None:
                return {"reply": replies.no_requests()}
            ticket: dict[str, Any] = found
        except UmsNotFound:
            return {"reply": replies.request_not_found(number or "")}
        except UmsUnauthorized:
            return {"reply": replies.session_ended()}
        except UmsUnavailable:
            return {"reply": replies.data_unavailable("requests", replies.RMS_HISTORY_LINK)}
        return {"reply": replies.request_status(ticket, latest=not number)}

    async def leave_status(state: TurnState) -> dict[str, Any]:
        rows, failed = await lookup(
            state,
            "hostel leave records",
            replies.LEAVE_LINK,
            lambda: ums.hostel_leaves(state["api_token"]),
        )
        return {"reply": failed or replies.leave_status(rows, campus_now().date())}

    async def fees(state: TurnState) -> dict[str, Any]:
        data, failed = await lookup(
            state, "fee records", replies.FEES_LINK, lambda: ums.fees(state["api_token"])
        )
        head = state["intent"].fee_head
        return {"reply": failed or replies.fees(data, campus_now().date(), head)}

    async def timetable(state: TurnState) -> dict[str, Any]:
        intent, now = state["intent"], campus_now()
        try:
            day = resolve_day(intent.day, now.date())
            after = resolve_after(intent.after, now)
        except ValueError:
            return {"reply": replies.unclear_day()}
        next_only = intent.after == NOW
        data, failed = await lookup(
            state,
            "timetable",
            replies.TIMETABLE_LINK,
            lambda: ums.timetable(state["api_token"], day, after),
        )
        return {"reply": failed or replies.timetable(data, now.date(), after, next_only)}

    async def exams(state: TurnState) -> dict[str, Any]:
        rows, failed = await lookup(
            state, "exam schedule", replies.EXAMS_LINK, lambda: ums.exams(state["api_token"])
        )
        if failed:
            return {"reply": failed}
        today, mention = campus_now().date(), state["intent"].course
        if mention:
            courses = list({r["course_code"]: r for r in rows}.values())
            match = match_course(mention, courses)
            if match.course is None:
                reply = replies.exams(rows, today)
                reply.sentences.insert(
                    0,
                    f'I couldn\'t match "{mention}" to one of your courses, '
                    "so here are all your exams.",
                )
                return {"reply": reply}
            rows = [r for r in rows if r["course_code"] == match.course["course_code"]]
        return {"reply": replies.exams(rows, today)}

    async def assignments(state: TurnState) -> dict[str, Any]:
        rows, failed = await lookup(
            state,
            "assignments",
            replies.ASSIGNMENTS_LINK,
            lambda: ums.assignments(state["api_token"]),
        )
        if failed:
            return {"reply": failed}
        today, mention = campus_now().date(), state["intent"].course
        if mention:
            match = match_course(mention, list({r["course_code"]: r for r in rows}.values()))
            if match.course is None:
                # No pending work in a course that was named: say so, then list the rest.
                reply = replies.assignments(rows, today)
                reply.sentences.insert(0, f'You have no pending assignments for "{mention}".')
                return {"reply": reply}
            code = match.course["course_code"]
            reply = replies.assignments([r for r in rows if r["course_code"] == code], today)
            return {"reply": reply}
        return {"reply": replies.assignments(rows, today)}

    async def attendance(state: TurnState) -> dict[str, Any]:
        try:
            rows = await ums.attendance(state["api_token"])
        except UmsUnauthorized:
            return {"reply": replies.session_ended()}
        except UmsUnavailable:
            log.warning("attendance lookup failed")
            return {"reply": replies.data_unavailable()}

        mention, rank = state["intent"].course, state["intent"].rank
        if rank and not mention:
            return {"reply": replies.ranked_attendance(rows, rank)}
        if not mention:
            return {"reply": replies.overall_attendance(rows)}
        match = match_course(mention, rows)
        if match.course is not None:
            return {"reply": replies.course_attendance(match.course)}
        if match.ambiguous:
            return {"reply": replies.course_ambiguous(match)}
        return {"reply": replies.course_not_found(mention, rows)}

    async def other(state: TurnState) -> dict[str, Any]:
        intent = state["intent"]
        if intent.intent == "greeting":
            return {"reply": replies.greeting(state["first_name"])}
        if intent.intent == "help":
            return {"reply": replies.help_reply()}
        if intent.intent == "unsupported":
            return {"reply": replies.unsupported(intent.feature)}
        return {"reply": replies.out_of_scope()}

    nodes = {
        "policy": policy,
        "navigate": navigate,
        "request_status": request_status,
        "leave_status": leave_status,
        "attendance": attendance,
        "fees": fees,
        "timetable": timetable,
        "exams": exams,
        "assignments": assignments,
        "other": other,
    }
    do_nodes = make_do_nodes(ums, classifier)
    nodes.update(do_nodes)

    def start(state: TurnState) -> str:
        # A pending Do action takes the next turn: its missing detail or the yes/no answer.
        return "resume" if state.get("pending") else "classify"

    graph = StateGraph(TurnState)
    graph.add_node("classify", classify)
    for name, node in nodes.items():
        graph.add_node(name, node)
        if name != "resume":
            graph.add_edge(name, END)
    graph.add_conditional_edges(
        "resume", lambda s: "classify" if s.get("reroute") else END, ["classify", END]
    )
    graph.add_conditional_edges(START, start, {"resume": "resume", "classify": "classify"})
    graph.add_conditional_edges("classify", route, {n: n for n in nodes if n != "resume"})
    return graph.compile()
