"""Proactive nudges for the widget badge (M6 part 4).

Built by code from the student's own portal data, like every other reply (rule 4): a fee due
within a week or overdue, a course below the attendance line, an assignment due today or
tomorrow. Each nudge carries the question the widget asks when it is tapped, so the full
answer comes through the normal turn path. Ids are stable for a day, so the widget can tell
which ones the student has already seen.
"""

from datetime import date
from typing import Any

from orchestrator.courses import spoken_code
from orchestrator.dates import spoken_day
from orchestrator.replies import rupees

FEE_WINDOW_DAYS = 7


def _nudge(kind: str, key: str, text: str, ask: str, priority: str, today: date) -> dict[str, str]:
    return {
        "id": f"{kind}:{key}:{today.isoformat()}",
        "kind": kind,
        "text": text,
        "ask": ask,
        "priority": priority,
    }


def fee_nudges(fees: dict[str, Any], today: date) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if fees.get("overdue_due", 0) > 0:
        out.append(
            _nudge(
                "fee",
                "overdue",
                f"{rupees(fees['overdue_due'])} rupees of your fees is overdue.",
                "Which of my fees are overdue?",
                "high",
                today,
            )
        )
    soon = sorted(
        (
            i
            for i in fees.get("items", [])
            if i["due"] > 0
            and not i["overdue"]
            and 0 <= (date.fromisoformat(i["due_date"]) - today).days <= FEE_WINDOW_DAYS
        ),
        key=lambda i: i["due_date"],
    )
    if soon:
        first = soon[0]
        when = spoken_day(date.fromisoformat(first["due_date"]), today)
        out.append(
            _nudge(
                "fee",
                first["head"],
                f"Your {first['head']} of {rupees(first['due'])} rupees is due {when}.",
                f"How much is my {first['head']}?",
                "normal",
                today,
            )
        )
    return out


def attendance_nudges(rows: list[dict[str, Any]], today: date) -> list[dict[str, str]]:
    low = sorted(
        (r for r in rows if r["percent"] is not None and not r["meets_threshold"]),
        key=lambda r: r["percent"],
    )
    if not low:
        return []
    worst = low[0]
    threshold = round(worst["threshold"])
    name = f"{spoken_code(worst['course_code'])}, {worst['course_title']}"
    if len(low) == 1:
        text = f"Your attendance in {name} is {round(worst['percent'])} percent, below {threshold}."
        ask = f"What's my attendance in {worst['course_title']}?"
    else:
        text = (
            f"You're below {threshold} percent in {len(low)} courses. "
            f"Lowest is {name} at {round(worst['percent'])} percent."
        )
        ask = "What's my attendance?"
    return [_nudge("attendance", worst["course_code"], text, ask, "high", today)]


def assignment_nudges(rows: list[dict[str, Any]], today: date) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for r in sorted(rows, key=lambda r: (r["last_date"], r["id"])):
        if r["days_left"] > 1:
            continue
        when = "today" if r["days_left"] <= 0 else "tomorrow"
        out.append(
            _nudge(
                "assignment",
                str(r["id"]),
                f"{r['title']} for {spoken_code(r['course_code'])} is due {when}.",
                "What assignments do I have pending?",
                "normal",
                today,
            )
        )
    return out


def build(
    fees: dict[str, Any] | None,
    attendance: list[dict[str, Any]] | None,
    assignments: list[dict[str, Any]] | None,
    today: date,
) -> list[dict[str, str]]:
    """Every nudge, most urgent first. A source that failed to load is simply skipped."""
    found = [
        *(fee_nudges(fees, today) if fees else []),
        *(attendance_nudges(attendance, today) if attendance else []),
        *(assignment_nudges(assignments, today) if assignments else []),
    ]
    return sorted(found, key=lambda n: n["priority"] != "high")
