"""Track replies: request status read digit by digit, hostel leave status."""

from datetime import date
from typing import Any

from orchestrator import replies

TODAY = date(2026, 11, 26)


def ticket(status: str, feedback: bool = False, remarks: str | None = None) -> dict[str, Any]:
    return {"number": "10019", "speakable": "1 0 0 1 9", "request_id": "ITS/Nov-26/10019",
            "title": "Wi-Fi keeps disconnecting", "sub_category": "Wi-Fi", "status": status,
            "closing_remarks": remarks, "can_give_feedback": feedback}  # fmt: skip


def test_open_request_is_read_digit_by_digit() -> None:
    reply = replies.request_status(ticket("OPEN"), latest=True)
    assert reply.sentences == [
        "Your latest request, number 1 0 0 1 9, Wi-Fi keeps disconnecting, "
        "is open and waiting for the department."
    ]
    assert reply.card["items"][0]["value"] == "ITS/Nov-26/10019"


def test_closed_request_gives_remarks_and_asks_for_feedback() -> None:
    reply = replies.request_status(
        ticket("CLOSED", feedback=True, remarks="Router replaced."), latest=False
    )
    assert reply.sentences[0].startswith("Request, number 1 0 0 1 9")
    assert "The department's note: Router replaced." in reply.sentences
    assert reply.sentences[-1].startswith("Was your issue resolved?")


def test_unknown_request_number() -> None:
    assert replies.request_not_found("10018").sentences[0] == (
        "I couldn't find request 1 0 0 1 8 among your requests."
    )


def leave(start: str, end: str, status: str) -> dict[str, Any]:
    return {"from_date": start, "to_date": end, "status": status, "reason": "Family function"}


def test_leave_status_latest_first() -> None:
    reply = replies.leave_status(
        [
            leave("2026-12-04", "2026-12-06", "PENDING"),
            leave("2026-10-01", "2026-10-02", "APPROVED"),
        ],
        TODAY,
    )
    assert reply.sentences == [
        "Your latest hostel leave, from Friday, 4 December to Sunday, 6 December, "
        "is pending approval."
    ]
    assert [i["value"] for i in reply.card["items"]] == ["Pending", "Approved"]


def test_no_leave() -> None:
    assert replies.leave_status([], TODAY).text == "You don't have any hostel leave applications."
