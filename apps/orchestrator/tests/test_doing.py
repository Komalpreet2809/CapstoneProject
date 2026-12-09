"""Do, end to end through the turn API: nothing is written until a clear yes (rule 2), the
write carries one idempotency key (rule 3), a similar open request is offered first (rule 7).

A fake Mini UMS records every write it receives.
"""

import json
from datetime import timedelta
from typing import Any

import httpx
import pytest
from fakeredis import FakeAsyncRedis

from orchestrator.actions import block_from, complaint_from, leave_from, room_from
from orchestrator.dates import campus_now
from orchestrator.intent import RulesClassifier
from orchestrator.main import create_app
from orchestrator.settings import Settings

TOKEN = "student-token"
KEY = {"X-Internal-Key": "test-key"}
PROFILE = {"reg_no": "24100001", "name": "Aarav Mehta", "hostel_block": "BH-3", "room": "412"}
SIMILAR = {"number": "10019", "speakable": "1 0 0 1 9", "request_id": "ITS/Nov-26/10019",
           "title": "Wi-Fi keeps disconnecting"}  # fmt: skip


class FakeUms:
    def __init__(self) -> None:
        self.writes: list[tuple[str, dict[str, Any], str]] = []
        self.duplicate = False
        self.notes_down = False

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("Authorization") != f"Bearer {TOKEN}" and request.method == "POST":
            return httpx.Response(401, json={"detail": "Session expired"})
        path = request.url.path
        if path == "/me":
            return httpx.Response(200, json=PROFILE)
        if path == "/catalogue/menu":
            entry = {"id": "fee-dashboard", "label": "Fee Dashboard", "keywords": ["fee"]}
            group = {"label": "Fees", "entries": [entry]}
            return httpx.Response(
                200, json={"menu": [{"label": "Administrative", "groups": [group]}]}
            )
        if path == "/catalogue/rms":
            return httpx.Response(200, json={"declarations": {"version": "2026-11"}})
        if request.method == "POST":
            body = json.loads(request.content)
            key = request.headers.get("Idempotency-Key", "")
            replay = bool(key) and any(k == key for _, _, k in self.writes)
            self.writes.append((path, body, key))
            if path == "/me/tickets/10019/notes":
                return httpx.Response(503) if self.notes_down else httpx.Response(200, json=SIMILAR)
            if path == "/me/tickets":
                if self.duplicate and not body.get("allow_duplicate"):
                    return httpx.Response(409, json={"detail": "similar", "similar": SIMILAR})
                ticket = {"number": "12107", "speakable": "1 2 1 0 7",
                          "request_id": "HST/Nov-26/12107", "title": body["title"]}  # fmt: skip
                return httpx.Response(200 if replay else 201, json=ticket)
            if path == "/me/hostel-leaves":
                if body["from_date"] < campus_now().date().isoformat():
                    return httpx.Response(422, json={"detail": "Leave cannot start in the past"})
                leave = {"id": 7, "from_date": body["from_date"], "to_date": body["to_date"]}
                return httpx.Response(201, json=leave | {"days": 3})
        return httpx.Response(404)


@pytest.fixture
def ums() -> FakeUms:
    return FakeUms()


@pytest.fixture
def client(ums: FakeUms) -> httpx.AsyncClient:
    app = create_app(
        Settings(internal_api_key="test-key"),
        checks={},
        redis=FakeAsyncRedis(),
        ums_transport=httpx.MockTransport(ums.handle),
        classifier=RulesClassifier(),
    )
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def session(client: httpx.AsyncClient) -> str:
    response = await client.post("/sessions", json={"api_token": TOKEN}, headers=KEY)
    sid: str = response.json()["session_id"]
    return sid


async def say(client: httpx.AsyncClient, sid: str, text: str) -> tuple[str, dict[str, Any]]:
    response = await client.post(f"/sessions/{sid}/turns", json={"text": text}, headers=KEY)
    events = [json.loads(line) for line in response.text.splitlines() if line.strip()]
    spoken = " ".join(e["text"] for e in events if e["type"] == "sentence")
    card = next(e["card"] for e in events if e["type"] == "card")
    return spoken, card


async def test_complaint_is_read_back_and_written_only_after_yes(
    client: httpx.AsyncClient, ums: FakeUms
) -> None:
    sid = await session(client)
    spoken, card = await say(client, sid, "Log a complaint, the fan in my room is not working")
    assert spoken.startswith("I'll log a Hostel request, Electrical, for BH-3 room 412:")
    assert "accept the RMS declarations" in spoken
    assert card["kind"] == "confirm"
    assert ums.writes == []  # read-back only

    spoken, _ = await say(client, sid, "hmm")
    assert spoken.startswith("I haven't done anything yet.")
    assert ums.writes == []  # unclear is never a yes

    spoken, card = await say(client, sid, "yes")
    assert spoken.startswith("Done. Your request number is 1 2 1 0 7.")
    [(path, body, key)] = ums.writes
    assert path == "/me/tickets"
    assert body["category"] == "HOSTEL" and body["sub_category"] == "Electrical"
    assert (body["block"], body["room"]) == ("BH-3", "412")
    assert body["declaration_version"] == "2026-11" and body["channel"] == "voice"
    assert key.startswith("voice-")

    spoken, _ = await say(client, sid, "yes")  # nothing pending any more
    assert len(ums.writes) == 1


async def test_no_cancels_and_two_unclear_answers_drop_the_action(
    client: httpx.AsyncClient, ums: FakeUms
) -> None:
    sid = await session(client)
    await say(client, sid, "the tap in my washroom is leaking")
    spoken, _ = await say(client, sid, "nahi")
    assert spoken == "Okay, I haven't logged the request."

    await say(client, sid, "the tap in my washroom is leaking")
    await say(client, sid, "what?")
    spoken, _ = await say(client, sid, "the weather is nice")
    assert spoken == "Okay, I haven't logged the request."
    assert ums.writes == []


async def test_similar_open_request_is_offered_first(
    client: httpx.AsyncClient, ums: FakeUms
) -> None:
    ums.duplicate = True
    sid = await session(client)
    await say(client, sid, "my wifi keeps disconnecting")
    spoken, card = await say(client, sid, "yes")
    assert "You already have an open request like this: number 1 0 0 1 9" in spoken
    assert card["kind"] == "confirm"

    assert "Shall I add what you said to it as a note?" in spoken
    assert ums.writes[1:] == []  # offered, nothing written yet

    spoken, _ = await say(client, sid, "yes")
    assert spoken.startswith("Done. I've added your note to request number 1 0 0 1 9.")
    first, second = ums.writes
    assert first[0] == "/me/tickets"
    assert second[0] == "/me/tickets/10019/notes"  # a note on the open one, not a second ticket
    assert second[1] == {"note": first[1]["description"]}


async def test_a_failed_note_is_not_retried(client: httpx.AsyncClient, ums: FakeUms) -> None:
    # Notes carry no idempotency key, so a retry after a timeout could add the note twice.
    ums.duplicate, ums.notes_down = True, True
    sid = await session(client)
    await say(client, sid, "my wifi keeps disconnecting")
    await say(client, sid, "yes")
    spoken, _ = await say(client, sid, "yes")
    assert spoken.startswith("I couldn't confirm the note was added.")
    await say(client, sid, "yes")
    assert [path for path, _, _ in ums.writes].count("/me/tickets/10019/notes") == 1


async def test_leave_asks_for_missing_details_then_applies(
    client: httpx.AsyncClient, ums: FakeUms
) -> None:
    sid = await session(client)
    spoken, _ = await say(client, sid, "I want to apply for hostel leave")
    assert spoken.startswith("Which dates?")
    spoken, _ = await say(client, sid, "from friday to sunday")
    assert spoken == "What's the reason for your leave?"
    spoken, _ = await say(client, sid, "my cousin's wedding")
    assert spoken.startswith("I'll apply for hostel leave from ")
    assert "reason: My cousin's wedding." in spoken
    assert ums.writes == []
    spoken, _ = await say(client, sid, "haan")
    assert spoken.startswith("Done. Your hostel leave for 3 days")
    [(path, body, _)] = ums.writes
    assert path == "/me/hostel-leaves" and body["reason"] == "My cousin's wedding"


async def test_refused_write_says_so_and_saves_nothing(
    client: httpx.AsyncClient, ums: FakeUms
) -> None:
    sid = await session(client)
    yesterday = (campus_now().date() - timedelta(days=1)).isoformat()
    tomorrow = (campus_now().date() + timedelta(days=1)).isoformat()
    await say(client, sid, f"apply for leave from {yesterday} to {tomorrow} because of a wedding")
    spoken, _ = await say(client, sid, "yes")
    assert spoken == (
        "I couldn't apply for the leave: Leave cannot start in the past. Nothing was saved."
    )


@pytest.mark.parametrize(
    ("text", "block"),
    [("BH 3", "BH-3"), ("boys hostel 3", "BH-3"), ("GH-1 room 207", "GH-1"),
     ("girls hostel 2", "GH-2"), ("block 34 room 201", "Block 34"), ("my room", None)],
)  # fmt: skip
def test_block_from(text: str, block: str | None) -> None:
    assert block_from(text) == block


@pytest.mark.parametrize(
    ("text", "room"), [("room 412", "412"), ("room no. 207", "207"), ("BH-3 412", "412"),
                       ("my room", None)],
)  # fmt: skip
def test_room_from(text: str, room: str | None) -> None:
    assert room_from(text) == room


@pytest.mark.parametrize(
    ("text", "category", "sub"),
    [
        ("the fan is not working", "HOSTEL", "Electrical"),
        ("wifi keeps disconnecting", "IT", "Wi-Fi"),
        ("washroom tap leaking", "HOSTEL", "Plumbing"),
        ("my CA marks are wrong", "ACADEMIC", "Marks Discrepancy"),
        ("fee payment not updated", "FEE", "Payment Not Updated"),
        ("log a complaint about something odd", "OTHER", "General Query"),
    ],
)
def test_complaint_category(text: str, category: str, sub: str) -> None:
    args, _ = complaint_from(text, PROFILE)
    assert (args["category"], args["sub_category"]) == (category, sub)


def test_complaint_location_said_beats_profile_and_missing_is_asked() -> None:
    args, missing = complaint_from("the light in GH-2 room 118 is broken", PROFILE)
    assert (args["block"], args["room"], missing) == ("GH-2", "118", None)
    _, missing = complaint_from("the light is broken", {"hostel_block": None, "room": None})
    assert missing == "location"


def test_leave_dates_and_reason() -> None:
    today = campus_now().date()
    args, missing = leave_from("apply for leave tomorrow because I have a doctor visit", today)
    assert args["from_date"] == args["to_date"] == (today + timedelta(days=1)).isoformat()
    assert (args["reason"], missing) == ("I have a doctor visit", None)
    _, missing = leave_from("apply for leave", today)
    assert missing == "dates"


def test_leave_span_from_next_friday_to_next_sunday() -> None:
    """Found in live testing: on a Friday, 'next Sunday' came before 'next Friday'."""
    from datetime import date

    friday = date(2026, 12, 4)
    args, missing = leave_from(
        "Apply for leave from next friday to next sunday because of my cousin's wedding", friday
    )
    assert (args["from_date"], args["to_date"]) == ("2026-12-11", "2026-12-13")
    assert (args["reason"], missing) == ("my cousin's wedding", None)


def test_readback_uses_an_before_vowels() -> None:
    from orchestrator import replies

    args, _ = complaint_from("my wifi keeps disconnecting", PROFILE)
    assert replies.ticket_readback(args, "IT Services").text.startswith(
        "I'll log an IT Services request"
    )
    args, _ = complaint_from("the fan is broken", PROFILE)
    assert replies.ticket_readback(args, "Hostel").text.startswith("I'll log a Hostel request")


async def test_another_question_drops_the_pending_action(
    client: httpx.AsyncClient, ums: FakeUms
) -> None:
    sid = await session(client)
    await say(client, sid, "the fan in my room is not working")
    spoken, card = await say(client, sid, "what's the status of my latest complaint")
    assert "haven't done anything" not in spoken
    assert card["kind"] != "confirm"
    assert ums.writes == []
    spoken, _ = await say(client, sid, "yes")  # nothing is pending any more
    assert ums.writes == []


async def test_replies_follow_the_sticky_language(client: httpx.AsyncClient, ums: FakeUms) -> None:
    sid = await session(client)
    first, _ = await say(client, sid, "open fee dashboard")
    assert first == "Opening Fee Dashboard."
    one, _ = await say(client, sid, "mera fee dashboard kholo")  # one Hinglish turn: no switch
    two, _ = await say(client, sid, "mera fee dashboard khol do na")  # second in a row: switch
    assert "khol raha hoon" not in one and two.endswith("khol raha hoon.")
    await say(client, sid, "Hindi mein bolo")  # an explicit request switches at once
    hindi, _ = await say(client, sid, "fee dashboard kholo")
    assert hindi.endswith("खोल रहा हूँ।")


async def test_asking_for_a_language_is_acknowledged(client: httpx.AsyncClient) -> None:
    sid = await session(client)
    spoken, _ = await say(client, sid, "Hindi mein bolo")
    assert spoken == "ठीक है, अब मैं हिंदी में जवाब दूँगा।"
    spoken, _ = await say(client, sid, "reply in English please")
    assert spoken == "Okay, I'll reply in English from now on."


async def test_rulebook_answer_is_cited(client: httpx.AsyncClient, ums: FakeUms) -> None:
    sid = await session(client)
    spoken, card = await say(client, sid, "What is the minimum attendance required?")
    assert spoken.startswith("According to the Attendance Policy, section 2:")
    assert "75 percent" in spoken and "Source: Attendance Policy, issued 1 July 2026." in spoken
    assert card["title"] == "Attendance Policy"
    assert ums.writes == []


async def test_rulebook_unsure_offers_an_rms_request(
    client: httpx.AsyncClient, ums: FakeUms
) -> None:
    sid = await session(client)
    spoken, card = await say(client, sid, "What are the rules for keeping a pet in the hostel?")
    assert spoken.startswith("I'm not sure about that from the university rules.")
    assert card["kind"] == "confirm" and ums.writes == []
    spoken, _ = await say(client, sid, "yes")
    assert spoken.startswith("Done. Your request number is")
    [(_, body, _)] = ums.writes
    assert (body["category"], body["sub_category"]) == ("OTHER", "General Query")
    assert "pet in the hostel" in body["description"]


async def test_rulebook_in_hindi_keeps_the_quote_and_numbers(client: httpx.AsyncClient) -> None:
    sid = await session(client)
    await say(client, sid, "Hindi mein bolo")
    spoken, _ = await say(client, sid, "What is the fine for late entry in the hostel?")
    assert spoken.startswith("नियमावली (Hostel Rules, सेक्शन 8) के अनुसार:")
    assert "500 rupees" in spoken and "स्रोत: Hostel Rules, जारी 1 जुलाई 2026।" in spoken


# --- escalation and hand-off (M6) -------------------------------------------------------------


async def staff(client: httpx.AsyncClient, path: str) -> Any:
    return (await client.get(f"/staff/{path}", headers=KEY)).json()


async def test_asking_for_a_person_hands_off(client: httpx.AsyncClient) -> None:
    sid = await session(client)
    spoken, card = await say(client, sid, "I want to talk to a real person")
    assert spoken == "I've passed this to a staff member, who will follow up with you."
    assert card["title"] == "Passed to staff"
    [esc] = await staff(client, "escalations")
    assert (esc["reason"], esc["priority"], esc["status"]) == ("asked_human", "NORMAL", "OPEN")
    assert esc["summary"][0].startswith("Student asked for a person")
    assert esc["session_id"] == sid and esc["reg_no"] == "24100001"


async def test_safety_words_escalate_as_urgent_in_the_students_language(
    client: httpx.AsyncClient,
) -> None:
    sid = await session(client)
    await say(client, sid, "Hindi mein bolo")
    spoken, _ = await say(client, sid, "hostel mein aag lagi hai, jaldi madad karo")
    assert spoken.startswith("अगर आप खतरे में हैं")
    [esc] = await staff(client, "escalations")
    assert (esc["reason"], esc["priority"], esc["language"]) == ("safety", "HIGH", "hi")
    assert esc["suggested_action"].startswith("Call the student now")


async def test_two_failures_hand_off_once(client: httpx.AsyncClient) -> None:
    sid = await session(client)
    await say(client, sid, "blorp zibble")
    spoken, _ = await say(client, sid, "wibble wobble")
    assert spoken.endswith("I've passed this to a staff member, who will follow up with you.")
    await say(client, sid, "flim flam")  # already handed off: no second package
    assert len(await staff(client, "escalations")) == 1
    [conv] = await staff(client, "conversations")
    assert conv["turns"] == 3 and conv["escalation_id"]


async def test_calm_conversation_is_logged_without_escalating(client: httpx.AsyncClient) -> None:
    sid = await session(client)
    await say(client, sid, "open fee dashboard")
    await say(client, sid, "thanks")
    assert await staff(client, "escalations") == []
    detail = await staff(client, f"conversations/{sid}")
    assert [t["said"] for t in detail["history"]] == ["open fee dashboard", "thanks"]


async def test_staff_can_acknowledge(client: httpx.AsyncClient) -> None:
    sid = await session(client)
    await say(client, sid, "talk to staff please")
    [esc] = await staff(client, "escalations")
    response = await client.post(f"/staff/escalations/{esc['id']}/ack?by=warden", headers=KEY)
    assert response.json()["status"] == "ACKNOWLEDGED"
    assert (await staff(client, "escalations"))[0]["acknowledged_by"] == "warden"


async def test_staff_routes_need_the_internal_key(client: httpx.AsyncClient) -> None:
    assert (await client.get("/staff/escalations")).status_code in (401, 403)
