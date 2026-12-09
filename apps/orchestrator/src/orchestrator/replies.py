"""Spoken replies and on-screen cards, built from tool output by code (D-029).

Every number spoken or shown comes from the Mini UMS API's attendance rows: counts as given,
percentages rounded to whole numbers. The LLM never writes a reply in M3, so numbers are
grounded by construction (rule 4). Sentences are short so text-to-speech can start on the
first one while the rest are still being sent.
"""

from dataclasses import dataclass, field
from datetime import date, time
from typing import Any

from orchestrator.courses import CourseMatch, spoken_code
from orchestrator.dates import spoken_date, spoken_day, spoken_time
from orchestrator.navigation import MenuEntry, NavMatch
from voiceserve_rag.rulebook import Answer

ATTENDANCE_LINK = {"href": "/attendance", "label": "Open attendance"}


@dataclass
class Reply:
    sentences: list[str]
    card: dict[str, Any] = field(default_factory=dict)

    @property
    def text(self) -> str:
        return " ".join(self.sentences)


def _classes(n: int) -> str:
    return f"{n} class" if n == 1 else f"{n} classes"


def _pct(row: dict[str, Any]) -> int | None:
    return None if row["percent"] is None else round(row["percent"])


def _status(row: dict[str, Any]) -> str:
    pct = row["percent"]
    if pct is None:
        return "none"
    if not row["meets_threshold"]:
        return "low"
    return "warn" if pct < row["threshold"] + 5 else "ok"


def _hint(row: dict[str, Any]) -> str:
    if row["percent"] is None:
        return "No classes held yet"
    if not row["meets_threshold"]:
        return (
            f"Attend the next {_classes(row['classes_needed'])} to reach {round(row['threshold'])}%"
        )
    n = row["can_miss"]
    return "Don't miss the next class" if n == 0 else f"Can miss {_classes(n)}"


def _card_row(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "code": row["course_code"],
        "title": row["course_title"],
        "attended": row["attended"],
        "held": row["held"],
        "percent": _pct(row),
        "status": _status(row),
        "hint": _hint(row),
    }


def _card(rows: list[dict[str, Any]], summary: str, highlight: str | None = None) -> dict[str, Any]:
    return {
        "kind": "attendance",
        "title": "Attendance",
        "summary": summary,
        "rows": [_card_row(r) for r in rows],
        "highlight": highlight,
        "link": ATTENDANCE_LINK,
    }


def _name(row: dict[str, Any]) -> str:
    return f"{spoken_code(row['course_code'])}, {row['course_title']}"


def course_attendance(row: dict[str, Any]) -> Reply:
    threshold = round(row["threshold"])
    if row["percent"] is None:
        sentences = [
            f"No classes have been held yet in {_name(row)}, so there's no attendance yet."
        ]
    else:
        sentences = [
            f"In {_name(row)}, you've attended {row['attended']} of {row['held']} classes.",
            f"That's {_pct(row)} percent.",
        ]
        if not row["meets_threshold"]:
            sentences.append(
                f"That's below the {threshold} percent minimum. "
                f"Attend the next {_classes(row['classes_needed'])} in a row to reach it."
            )
        elif row["can_miss"] == 0:
            sentences.append(
                f"You're just at the {threshold} percent minimum, so don't miss the next class."
            )
        else:
            sentences.append(
                f"You can miss up to {_classes(row['can_miss']).replace(' class', ' more class')} "
                f"and stay above {threshold} percent."
            )
    return Reply(sentences, _card([row], sentences[0], highlight=row["course_code"]))


def overall_attendance(rows: list[dict[str, Any]]) -> Reply:
    if not rows:
        return Reply(
            ["You don't have any registered courses this term, so there's no attendance yet."],
            {"kind": "message", "title": "Attendance", "body": "No registered courses this term."},
        )
    held = [r for r in rows if r["percent"] is not None]
    low = [r for r in held if not r["meets_threshold"]]
    threshold = round(rows[0]["threshold"])
    sentences: list[str] = []
    if not low:
        sentences.append(
            f"You're at or above {threshold} percent in all {len(held)} "
            "of your courses with classes so far."
        )
        tightest = min(held, key=lambda r: r["can_miss"], default=None)
        if tightest is not None:
            sentences.append(f"The closest is {_name(tightest)} at {_pct(tightest)} percent.")
    else:
        sentences.append(
            f"You're below {threshold} percent in {len(low)} of your {len(held)} "
            "courses with classes so far."
        )
        for row in sorted(low, key=lambda r: r["percent"]):
            sentences.append(
                f"{_name(row)} is at {_pct(row)} percent; "
                f"attend the next {_classes(row['classes_needed'])} to reach {threshold}."
            )
    return Reply(
        sentences, _card(rows, sentences[0], highlight=low[0]["course_code"] if low else None)
    )


def ranked_attendance(rows: list[dict[str, Any]], rank: str) -> Reply:
    """Which course has the lowest (or highest) attendance; ties are named together."""
    held = [r for r in rows if r["percent"] is not None]
    if not held:
        return overall_attendance(rows)
    pick = min if rank == "lowest" else max
    target = pick(round(r["percent"]) for r in held)
    top = sorted((r for r in held if round(r["percent"]) == target), key=lambda r: r["course_code"])
    which = "lowest" if rank == "lowest" else "highest"
    names = " and ".join(_name(r) for r in top)
    sentences = [f"Your {which} attendance is in {names}, at {target} percent."]
    if len(top) == 1:
        r = top[0]
        sentences.append(f"You've attended {r['attended']} of {r['held']} classes.")
        sentences += course_attendance(r).sentences[2:]  # what to do next
    return Reply(sentences, _card(rows, sentences[0], highlight=top[0]["course_code"]))


def course_not_found(mention: str, rows: list[dict[str, Any]]) -> Reply:
    sentence = f'I couldn\'t find a course matching "{mention}" in your registered courses.'
    return Reply(
        [sentence, "Here are the courses I can see."],
        _card(rows, sentence),
    )


def course_ambiguous(match: CourseMatch) -> Reply:
    options = " or ".join(_name(c) for c in match.candidates[:3])
    sentence = f"Did you mean {options}?"
    return Reply([sentence], _card(match.candidates, sentence))


# --- non-attendance replies ------------------------------------------------------------------


def _message(title: str, body: str, link: dict[str, str] | None = None) -> dict[str, Any]:
    card: dict[str, Any] = {"kind": "message", "title": title, "body": body}
    if link:
        card["link"] = link
    return card


def greeting(first_name: str) -> Reply:
    s = [
        f"Hi {first_name}!",
        "Ask me about your attendance, fees, timetable, exams or assignments.",
    ]
    return Reply(s, _message("VoiceServe", " ".join(s)))


def help_reply() -> Reply:
    s = [
        "I can tell you your attendance, fee dues, timetable, exams and seating, "
        "and pending assignments.",
        "I can also log a complaint, apply for hostel leave, track them, and open any page.",
    ]
    return Reply(s, _message("What I can do", " ".join(s)))


def unsupported(feature: str | None) -> Reply:
    what = feature or "that"
    s = [
        f"I can't help with {what} by voice yet.",
        "I can tell you your attendance, fees, timetable, exams or assignments.",
    ]
    return Reply(s, _message("Not available yet", " ".join(s)))


def out_of_scope() -> Reply:
    s = [
        "Sorry, I can only help with your student portal.",
        "Try asking about your attendance, fees or timetable.",
    ]
    return Reply(s, _message("Outside what I can do", " ".join(s)))


def session_ended() -> Reply:
    s = ["Your portal session has ended.", "Please log in again to continue."]
    return Reply(s, _message("Session ended", " ".join(s), {"href": "/login", "label": "Log in"}))


def data_unavailable(what: str = "attendance records", link: dict[str, str] | None = None) -> Reply:
    # Rule 5: say so, never guess.
    s = [f"I couldn't reach your {what} just now.", "Please try again in a moment."]
    return Reply(s, _message(f"Couldn't load {what}", " ".join(s), link or ATTENDANCE_LINK))


# --- fees, timetable, exams, assignments ------------------------------------------------------
# Every amount, date, time and count is read from the API response; code only counts rows and
# formats them (rule 4).

FEES_LINK = {"href": "/m/fee-dashboard", "label": "Open fee dashboard"}
TIMETABLE_LINK = {"href": "/m/time-table", "label": "Open time table"}
EXAMS_LINK = {"href": "/m/exam-date-sheet", "label": "Open date sheet"}
ASSIGNMENTS_LINK = {"href": "/m/pending-assignments", "label": "Open assignments"}
SPOKEN_LIMIT = 4  # beyond this, rows go on the card only


# --- Do: read-back, confirmation and results (rule 2) -------------------------------------------
# What is read back is exactly what will be sent: the same dict, rendered here.

CONFIRM_HINT = "Say yes to go ahead, or no to cancel."


def _confirm_card(title: str, rows: list[tuple[str, str]], note: str) -> dict[str, Any]:
    return {
        "kind": "confirm",
        "title": title,
        "rows": [{"label": k, "value": v} for k, v in rows],
        "note": note,
        "actions": [{"label": "Confirm", "say": "yes"}, {"label": "Change", "say": "change"}],
    }


def ticket_readback(args: dict[str, Any], category_label: str) -> Reply:
    where = f" for {args['block']} room {args['room']}" if args.get("block") else ""
    s = [
        f"I'll log {'an' if category_label[0] in 'AEIOU' else 'a'} {category_label} request, "
        f"{args['sub_category']},{where}: "
        f"{args['description']}.",
        "By confirming, you accept the RMS declarations.",
        f"Shall I go ahead? {CONFIRM_HINT}",
    ]
    rows = [("Category", f"{category_label} › {args['sub_category']}")]
    if args.get("block"):
        rows.append(("Location", f"{args['block']}, room {args['room']}"))
    rows.append(("Description", args["description"]))
    note = "Confirming accepts the RMS declarations shown on the Log Request page."
    return Reply(s, _confirm_card("Log this request?", rows, note))


def leave_readback(args: dict[str, Any], today: date) -> Reply:
    start, end = date.fromisoformat(args["from_date"]), date.fromisoformat(args["to_date"])
    if start == end:
        when = spoken_day(start, today)
    else:
        first = spoken_day(start, today).removeprefix("on ")
        when = f"from {first} to {spoken_day(end, today).removeprefix('on ')}"
    s = [
        f"I'll apply for hostel leave {when}, reason: {args['reason']}.",
        f"Shall I go ahead? {CONFIRM_HINT}",
    ]
    rows = [
        ("From", spoken_date(start)),
        ("To", spoken_date(end)),
        ("Reason", args["reason"]),
    ]
    return Reply(s, _confirm_card("Apply for hostel leave?", rows, "Your warden approves it."))


def ask_slot(slot: str) -> Reply:
    question = {
        "location": "Which block and room is it? For example, BH 3, room 412.",
        "description": "What's the problem? Describe it in a sentence.",
        "dates": "Which dates? For example, from Friday to Sunday, or just tomorrow.",
        "reason": "What's the reason for your leave?",
    }[slot]
    return Reply([question], _message("One more detail", question))


def not_confirmed() -> Reply:
    s = ["I haven't done anything yet.", CONFIRM_HINT]
    return Reply(s, _message("Waiting for your answer", " ".join(s)))


def cancelled(kind: str) -> Reply:
    what = "logged the request" if kind == "ticket" else "applied for leave"
    s = [f"Okay, I haven't {what}."]
    return Reply(s, _message("Cancelled", s[0]))


def change_request(kind: str) -> Reply:
    s = [
        "Okay, let's change it.",
        "Tell me the request again with the right details."
        if kind == "ticket"
        else "Tell me the leave again, with the dates and the reason.",
    ]
    return Reply(s, _message("Change", " ".join(s)))


def ticket_created(t: dict[str, Any]) -> Reply:
    s = [
        f"Done. Your request number is {t['speakable']}.",
        f"The full request ID is {t['request_id']}. You can follow it in RMS History.",
    ]
    items = [_item("Request ID", t["request_id"], t["title"], "ok")]
    return Reply(s, _list("Request logged", s[0], items, RMS_HISTORY_LINK))


def duplicate_offer(similar: dict[str, Any], note: str) -> Reply:
    # Rule 7: offer a note on the open request instead of a second one.
    s = [
        f"You already have an open request like this: number {similar['speakable']}, "
        f"{similar['title']}.",
        f"Shall I add what you said to it as a note? {CONFIRM_HINT}",
    ]
    rows = [("Open request", similar["request_id"]), ("Title", similar["title"]), ("Note", note)]
    return Reply(s, _confirm_card("Add a note instead?", rows, "Nothing is saved yet."))


def note_added(t: dict[str, Any]) -> Reply:
    s = [
        f"Done. I've added your note to request number {t['speakable']}.",
        f"The full request ID is {t['request_id']}. You can follow it in RMS History.",
    ]
    items = [_item("Request ID", t["request_id"], t["title"], "ok")]
    return Reply(s, _list("Note added", s[0], items, RMS_HISTORY_LINK))


def note_unconfirmed() -> Reply:
    s = [
        "I couldn't confirm the note was added.",
        "Please check the request in RMS History before trying again.",
    ]
    return Reply(s, _message("Note not confirmed", " ".join(s), RMS_HISTORY_LINK))


def leave_applied(leave: dict[str, Any], today: date) -> Reply:
    start = date.fromisoformat(leave["from_date"])
    days = leave["days"]
    s = [
        f"Done. Your hostel leave for {days} day{'s' if days != 1 else ''}, starting "
        f"{spoken_day(start, today).removeprefix('on ')}, is applied and pending approval."
    ]
    return Reply(s, _list("Leave applied", s[0], [], LEAVE_LINK))


def write_refused(detail: str, kind: str) -> Reply:
    what = "log the request" if kind == "ticket" else "apply for the leave"
    s = [f"I couldn't {what}: {detail.rstrip('.')}.", "Nothing was saved."]
    link = RMS_HISTORY_LINK if kind == "ticket" else LEAVE_LINK
    return Reply(s, _message("Not saved", " ".join(s), link))


# --- Hand-off to staff (rule 8) --------------------------------------------------------------


def handoff(reason: str) -> Reply:
    if reason == "safety":
        s = [
            "If you are in danger, call campus security or 112 right now.",
            "I've alerted staff as urgent, and someone will contact you.",
        ]
    elif reason == "asked_human":
        s = ["I've passed this to a staff member, who will follow up with you."]
    else:
        s = [
            "I'm sorry this has been frustrating.",
            "I've passed this to a staff member, who will follow up with you.",
        ]
    return Reply(s, _message("Passed to staff", " ".join(s)))


# --- Learn: rulebook answers, always cited ---------------------------------------------------

POLICY_PAGES = {
    "attendance-policy": "/m/attendance-policy",
    "examination-policy": "/m/exam-guidelines",
    "hostel-rules": "/m/hostel-guidelines",
}


def policy_answer(answer: Answer) -> Reply:
    """The rule quoted word for word, with document, section and date (brief: always cite)."""
    sec = answer.section
    s = [
        f"According to the {sec.title}, section {sec.number}: {answer.quote}",
        f"Source: {sec.title}, issued {sec.date_words}.",
    ]
    items = [_item(f"Section {sec.number}", sec.heading, f"Issued {sec.date_words}", "ok")]
    link = {"href": POLICY_PAGES.get(sec.doc_id, "/"), "label": f"Open {sec.title}"}
    return Reply(s, _list(sec.title, answer.quote, items, link))


def policy_unsure() -> Reply:
    s = [
        "I'm not sure about that from the university rules.",
        "Shall I log an RMS request with your question, so the right office can answer? "
        f"{CONFIRM_HINT}",
    ]
    rows = [("Category", "Other › General Query")]
    return Reply(s, _confirm_card("Ask the office?", rows, "Nothing is logged unless you say yes."))


# --- Track: requests and hostel leave -------------------------------------------------------

RMS_HISTORY_LINK = {"href": "/rms?tab=history", "label": "Open RMS history"}
LEAVE_LINK = {"href": "/m/hostel-leave", "label": "Open hostel leave"}
_TICKET_STATUS = {
    "OPEN": "is open and waiting for the department",
    "IN_PROGRESS": "is in progress with the department",
    "CLOSED": "is closed",
    "REOPENED": "was reopened and is with the department again",
}
_LEAVE_STATUS = {
    "PENDING": "is pending approval",
    "APPROVED": "has been approved",
    "REJECTED": "was not approved",
    "CANCELLED": "was cancelled",
}


def request_status(t: dict[str, Any], latest: bool) -> Reply:
    which = "Your latest request" if latest else "Request"
    s = [
        f"{which}, number {t['speakable']}, {t['title']}, {_TICKET_STATUS[t['status']]}.",
    ]
    if t["status"] == "CLOSED" and t.get("closing_remarks"):
        s.append(f"The department's note: {t['closing_remarks']}")
    if t.get("can_give_feedback"):
        s.append("Was your issue resolved? You can give feedback in RMS History.")
    items = [
        _item("Request ID", t["request_id"]),
        _item(
            "Status",
            t["status"].replace("_", " ").title(),
            t["sub_category"],
            "ok" if t["status"] == "CLOSED" else "warn",
        ),
    ]
    return Reply(s, _list(t["title"], s[0], items, RMS_HISTORY_LINK))


def no_requests() -> Reply:
    s = ["You haven't logged any requests yet."]
    return Reply(s, _message("RMS", s[0], {"href": "/rms", "label": "Log a request"}))


def request_not_found(number: str) -> Reply:
    spoken = " ".join(number)
    s = [f"I couldn't find request {spoken} among your requests.", "Please check the number."]
    return Reply(s, _message("Request not found", " ".join(s), RMS_HISTORY_LINK))


def leave_status(leaves: list[dict[str, Any]], today: date) -> Reply:
    if not leaves:
        s = ["You don't have any hostel leave applications."]
        return Reply(s, _list("Hostel leave", s[0], [], LEAVE_LINK))
    latest = leaves[0]  # the API lists newest first
    start = date.fromisoformat(latest["from_date"])
    end = date.fromisoformat(latest["to_date"])
    if start == end:
        span = spoken_day(start, today)
    else:
        first = spoken_day(start, today).removeprefix("on ")
        span = f"from {first} to {spoken_day(end, today).removeprefix('on ')}"
    s = [f"Your latest hostel leave, {span}, {_LEAVE_STATUS[latest['status']]}."]
    items = [
        _item(
            f"{_short_date(date.fromisoformat(r['from_date']))}-"
            f"{_short_date(date.fromisoformat(r['to_date']))}",
            r["status"].title(),
            r["reason"],
            {"APPROVED": "ok", "PENDING": "warn"}.get(r["status"], "low"),
        )
        for r in leaves[:5]
    ]
    return Reply(s, _list("Hostel leave", s[0], items, LEAVE_LINK))


def navigate(entry: MenuEntry) -> Reply:
    s = [f"Opening {entry.label}."]
    card = {"kind": "navigate", "title": entry.label, "body": entry.path, "href": entry.href}
    return Reply(s, card)


def already_here(entry: MenuEntry) -> Reply:
    s = [f"You're already on {entry.label}."]
    return Reply(s, _message(entry.label, s[0]))


def page_ambiguous(match: NavMatch) -> Reply:
    options = " or ".join(e.label for e in match.candidates)
    s = [f"Did you mean {options}?"]
    body = "Say the page name, for example: open " + match.candidates[0].label + "."
    return Reply(s, _message("Which page?", body))


def page_not_found(said: str) -> Reply:
    s = [
        f'I couldn\'t find a page called "{said}".',
        "Try the search at the top of the portal, or say the page name from the menu.",
    ]
    return Reply(s, _message("Page not found", " ".join(s)))


def unclear_day() -> Reply:
    s = [
        "Sorry, I didn't catch which day or time you meant.",
        "Try today, tomorrow, a weekday, or a time like after 2 PM.",
    ]
    return Reply(s, _message("Which day?", " ".join(s), TIMETABLE_LINK))


def rupees(amount: float) -> str:
    """Indian digit grouping: 120000 -> '1,20,000'; paise only when present."""
    whole, paise = divmod(round(amount * 100), 100)
    digits = str(whole)
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ",".join([g for g in (head, *groups) if g] + [tail])
    return f"{text}.{paise:02d}" if paise else text


def _plural(n: int, word: str, many: str | None = None) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {many or word + 's'}"


def _short_date(value: date) -> str:
    return f"{value.day} {value:%b}"


def _list(
    title: str, summary: str, items: list[dict[str, Any]], link: dict[str, str]
) -> dict[str, Any]:
    return {"kind": "list", "title": title, "summary": summary, "items": items, "link": link}


def _item(label: str, value: str, note: str = "", status: str = "none") -> dict[str, Any]:
    return {"label": label, "value": value, "note": note, "status": status}


def _fee_item(i: dict[str, Any]) -> dict[str, Any]:
    on = _short_date(date.fromisoformat(i["due_date"]))
    if i["due"] <= 0:
        return _item(i["head"], "Paid", f"₹{rupees(i['amount'])} paid in full", "ok")
    note = f"Overdue since {on}" if i["overdue"] else f"Due {on}"
    return _item(i["head"], f"₹{rupees(i['due'])}", note, "low" if i["overdue"] else "warn")


def fee_for_head(data: dict[str, Any], head: str, today: date) -> Reply:
    """One kind of fee ('hostel', 'examination', ...), across its instalments."""
    items = sorted(
        (i for i in data["items"] if head in i["head"].lower()), key=lambda i: i["due_date"]
    )
    label = f"{head.capitalize()} fee"
    if not items:
        s = [f"I couldn't find a {head} fee on your account.", "Here are all your fees."]
        reply = fees(data, today)
        return Reply(s + reply.sentences, reply.card)
    s = []
    for i in items:
        if i["due"] <= 0:
            s.append(f"Your {i['head']} of {rupees(i['amount'])} rupees is fully paid.")
            continue
        when = spoken_day(date.fromisoformat(i["due_date"]), today)
        if i["overdue"]:
            s.append(
                f"Your {i['head']} has {rupees(i['due'])} rupees pending, overdue since "
                f"{when.removeprefix('on ')}."
            )
        else:
            s.append(f"Your {i['head']} has {rupees(i['due'])} rupees pending, due {when}.")
    summary = s[0]
    return Reply(s, _list(label, summary, [_fee_item(i) for i in items], FEES_LINK))


def fees(data: dict[str, Any], today: date, head: str | None = None) -> Reply:
    if head:
        return fee_for_head(data, head, today)
    due = sorted((i for i in data["items"] if i["due"] > 0), key=lambda i: i["due_date"])
    if not due:
        s = ["You have no fees due right now.", "Your fee status is NIL."]
        return Reply(s, _list("Fees", s[0], [], FEES_LINK))
    s = [f"You have {rupees(data['total_due'])} rupees due in total."]
    if data["overdue_due"] > 0:
        s.append(f"{rupees(data['overdue_due'])} rupees of that is overdue.")
    upcoming = [i for i in due if not i["overdue"]]
    if upcoming:
        when = spoken_day(date.fromisoformat(upcoming[0]["due_date"]), today)
        s.append(f"The next payment, {upcoming[0]['head']}, is due {when}.")
    return Reply(s, _list("Fees", s[0], [_fee_item(i) for i in due], FEES_LINK))


def _class_words(e: dict[str, Any]) -> str:
    start = spoken_time(time.fromisoformat(e["start"]))
    mandatory = ", mandatory" if e["mandatory"] else ""
    name = f"{spoken_code(e['course_code'])}, {e['course_title']}"
    return f"{name}, at {start} in room {e['room']}{mandatory}"


def timetable(data: dict[str, Any], today: date, after: time | None, next_only: bool) -> Reply:
    day = date.fromisoformat(data["date"])
    when = spoken_day(day, today)
    entries = data["entries"][:1] if next_only else data["entries"]
    after_words = f" after {spoken_time(after)}" if after and not next_only else ""
    if next_only:
        s = (
            [f"Your next class is {_class_words(entries[0])}."]
            if entries
            else [f"You have no more classes {when}."]
        )
    elif not entries:
        s = [f"You have no classes {when}{after_words}."]
    else:
        s = [f"You have {_plural(len(entries), 'class', 'classes')} {when}{after_words}."]
        s += [f"{_class_words(e)}." for e in entries[:SPOKEN_LIMIT]]
        if len(entries) > SPOKEN_LIMIT:
            s.append(f"And {len(entries) - SPOKEN_LIMIT} more on screen.")
    items = [
        _item(
            f"{e['start'][:5]}-{e['end'][:5]}",
            e["course_code"],
            " · ".join(
                [e["course_title"], e["room"], e["kind"]]
                + (["Mandatory"] if e["mandatory"] else [])
            ),
            "warn" if e["mandatory"] else "none",
        )
        for e in entries
    ]
    title = f"Time table · {data['weekday']} {_short_date(day)}"
    return Reply(s, _list(title, s[0], items, TIMETABLE_LINK))


def exams(rows: list[dict[str, Any]], today: date) -> Reply:
    upcoming = sorted(
        (r for r in rows if date.fromisoformat(r["date"]) >= today),
        key=lambda r: (r["date"], r["start"]),
    )
    if not upcoming:
        s = ["You have no upcoming exams."]
        return Reply(s, _list("Upcoming exams", s[0], [], EXAMS_LINK))
    first = upcoming[0]
    when = spoken_day(date.fromisoformat(first["date"]), today)
    start = spoken_time(time.fromisoformat(first["start"]))
    s = [
        f"Your next exam is {spoken_code(first['course_code'])}, {first['course_title']}, "
        f"{first['exam_type']}, {when} at {start}."
    ]
    seat = first["seating"]
    if seat:
        s.append(f"Your seat is {seat['seat']} in room {seat['room']}, {seat['building']}.")
    else:
        s.append("Your seat hasn't been allotted yet.")
    if len(upcoming) > 1:
        s.append(f"You have {_plural(len(upcoming) - 1, 'more exam')} after that, on screen.")
    items = []
    for r in upcoming:
        seat_note = (
            [f"Seat {r['seating']['seat']}, room {r['seating']['room']}"] if r["seating"] else []
        )
        items.append(
            _item(
                f"{_short_date(date.fromisoformat(r['date']))} {r['start'][:5]}",
                r["course_code"],
                " · ".join([r["course_title"], r["exam_type"], *seat_note]),
            )
        )
    return Reply(s, _list("Upcoming exams", s[0], items, EXAMS_LINK))


def assignments(rows: list[dict[str, Any]], today: date) -> Reply:
    pending = sorted(rows, key=lambda r: (r["last_date"], r["id"]))
    if not pending:
        s = ["You have no pending assignments."]
        return Reply(s, _list("Pending assignments", s[0], [], ASSIGNMENTS_LINK))
    first = pending[0]
    when = spoken_day(date.fromisoformat(first["last_date"]), today)
    s = [
        f"You have {_plural(len(pending), 'pending assignment')}.",
        f"The next one is {first['title']} for {spoken_code(first['course_code'])}, "
        f"{first['course_title']}, due {when}.",
    ]
    items = []
    for r in pending:
        left = r["days_left"]
        status = "low" if left <= 1 else "warn" if left <= 3 else "ok"
        left_words = "due today" if left == 0 else f"{_plural(left, 'day')} left"
        due_on = _short_date(date.fromisoformat(r["last_date"]))
        items.append(
            _item(
                r["course_code"],
                r["title"],
                f"{r['course_title']} · Due {due_on} · {left_words}",
                status,
            )
        )
    return Reply(s, _list("Pending assignments", s[0], items, ASSIGNMENTS_LINK))
