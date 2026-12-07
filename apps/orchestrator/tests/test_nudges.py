from datetime import date

from orchestrator import nudges

TODAY = date(2026, 12, 7)  # a Monday


def fee(head: str, due: float, due_date: str, overdue: bool = False) -> dict:
    return {
        "head": head,
        "amount": due,
        "paid": 0,
        "due": due,
        "due_date": due_date,
        "overdue": overdue,
    }


def att(code: str, title: str, pct: float | None, ok: bool) -> dict:
    return {
        "course_code": code,
        "course_title": title,
        "percent": pct,
        "threshold": 75.0,
        "meets_threshold": ok,
    }


def task(i: int, left: int, last: str) -> dict:
    return {
        "id": i,
        "title": f"Assignment {i}",
        "course_code": "CSE326",
        "course_title": "Computer Networks",
        "last_date": last,
        "days_left": left,
    }


def test_fee_due_this_week_is_nudged_with_grounded_amount():
    fees = {"items": [fee("Hostel Fee", 45000, "2026-12-10")], "total_due": 45000, "overdue_due": 0}
    [n] = nudges.fee_nudges(fees, TODAY)
    assert "45,000 rupees" in n["text"] and "Hostel Fee" in n["text"]
    assert n["ask"] == "How much is my Hostel Fee?"
    assert n["id"] == "fee:Hostel Fee:2026-12-07"


def test_fee_far_away_is_not_nudged_but_overdue_is_high():
    fees = {
        "items": [fee("Tuition Fee", 1, "2027-01-30"), fee("Exam Fee", 2000, "2026-11-01", True)],
        "total_due": 2001,
        "overdue_due": 2000,
    }
    [n] = nudges.fee_nudges(fees, TODAY)
    assert n["priority"] == "high" and "2,000 rupees" in n["text"] and "overdue" in n["text"]


def test_attendance_names_the_one_low_course():
    rows = [att("CSE326", "Computer Networks", 68.4, False), att("MTH201", "Maths", 90, True)]
    [n] = nudges.attendance_nudges(rows, TODAY)
    assert "68 percent" in n["text"] and "below 75" in n["text"]
    assert n["ask"] == "What's my attendance in Computer Networks?"


def test_attendance_with_several_low_courses_names_the_lowest():
    rows = [
        att("CSE326", "Computer Networks", 70, False),
        att("MTH201", "Maths", 60, False),
        att("PHY101", "Physics", None, False),
    ]
    [n] = nudges.attendance_nudges(rows, TODAY)
    assert "2 courses" in n["text"] and "Maths at 60 percent" in n["text"]


def test_no_attendance_nudge_when_all_fine():
    assert nudges.attendance_nudges([att("CSE326", "CN", 80, True)], TODAY) == []


def test_assignments_due_today_or_tomorrow_only():
    rows = [task(1, 0, "2026-12-07"), task(2, 1, "2026-12-08"), task(3, 4, "2026-12-11")]
    out = nudges.assignment_nudges(rows, TODAY)
    assert [n["text"].split(" for ")[0] for n in out] == ["Assignment 1", "Assignment 2"]
    assert out[0]["text"].endswith("due today.") and out[1]["text"].endswith("due tomorrow.")


def test_build_puts_high_priority_first_and_skips_missing_sources():
    rows = [att("CSE326", "Computer Networks", 50, False)]
    out = nudges.build(None, rows, [task(1, 1, "2026-12-08")], TODAY)
    assert [n["kind"] for n in out] == ["attendance", "assignment"]
    assert nudges.build(None, None, None, TODAY) == []
