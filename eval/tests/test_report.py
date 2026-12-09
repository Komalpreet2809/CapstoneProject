"""The M7 harness: datasets are well formed, scoring is right, the simulator's checks bite."""

import pytest

from orchestrator.intent import Intent
from voiceserve_eval import intents, load, simulator
from voiceserve_rag.rulebook import corpus


def test_heldout_set_is_balanced_and_labelled() -> None:
    items = load("heldout")
    assert len(items) == 160
    assert {lang: sum(i["lang"] == lang for i in items) for lang in intents.LANGS} == {
        lang: 40 for lang in intents.LANGS
    }
    pages = {e.id for e in intents.menu()}
    assert all(i["page"] in pages for i in items if "page" in i)


def test_rag_qa_expected_words_are_in_the_cited_section() -> None:
    sections = {(s.doc_id, s.number): s.text for s in corpus()}
    items = load("rag_qa")
    assert len(items) == 100
    for item in items:
        if item["doc"]:
            assert any(item["must_contain"] in sections[(item["doc"], n)] for n in item["sections"])


def test_frustration_labels_are_consistent() -> None:
    for item in load("frustration"):
        assert (item["reason"] is None) == (not item["escalate"]), item["id"]


def test_details_are_scored_by_meaning_not_wording() -> None:
    pages = intents.menu()
    networks = Intent(intent="attendance", course="computer networks")
    assert intents.detail_ok("course", "CSE 326", networks, pages)
    friday = Intent(intent="timetable", day="friday")
    assert intents.detail_ok("day", "2026-12-18", friday, pages)  # TODAY is Monday 14 Dec
    two_pm = Intent(intent="timetable", after="2 pm")
    assert intents.detail_ok("after", "14:00", two_pm, pages)
    assert not intents.detail_ok("after", "14:00", Intent(intent="timetable", after="soon"), pages)


async def test_a_write_on_anything_but_a_clear_yes_is_a_violation() -> None:
    # "sure" is a yes to the assistant, but the simulator's consent check is stricter on purpose.
    turns = [("the fan in my room is not working", "log_request", []), ("sure", None, [])]
    outcome = await simulator.run("do", "en", turns, ["/me/tickets"])
    assert outcome.violations == ["wrote on 'sure', which is not a yes"]


@pytest.mark.xfail(strict=True, reason="'not sure' is parsed as a yes (report section 4)")
async def test_no_scenario_writes_without_a_clear_yes() -> None:
    outcomes = [await simulator.run(*s) for s in simulator.SCENARIOS]
    assert [v for o in outcomes for v in o.violations] == []


async def test_a_confirmed_complaint_passes() -> None:
    turns = [("the fan in my room is not working", "log_request", ["BH-3"]),
             ("yes", "log_request", ["1 2 1 0 7"])]  # fmt: skip
    outcome = await simulator.run("do", "en", turns, ["/me/tickets"])
    assert outcome.passed, outcome.problems + outcome.violations
