"""Item 1: intent and detail accuracy, development set vs held-out set, per language.

Each utterance takes the assistant's own path: language detection, the English working form for
non-English turns, then the free rules classifier. Details are scored by what they resolve to,
not by their wording: a course must match the right course code among the student's courses,
a day the right date, a page the right menu entry.

The held-out set (datasets/heldout.jsonl) was written without access to the classifier's word
lists and must never be used to tune them: misses are reported, not fixed against it.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Any

import yaml

from orchestrator.courses import match_course
from orchestrator.dates import NOW, resolve_after, resolve_day
from orchestrator.intent import Intent, RulesClassifier
from orchestrator.navigation import MenuEntry, entries_from_catalogue, match_page
from voiceserve_eval import ROOT, load, pct
from voiceserve_language.detect import detect
from voiceserve_language.working_form import to_working_form

TODAY = date(2026, 12, 14)  # the held-out set's "today", a Monday
LANGS = {"en": "English", "hinglish": "Hinglish", "hi": "Hindi", "pa": "Punjabi"}
DETAILS = ("course", "day", "after", "number", "page", "fee_head", "rank")
# The Computer Science student the held-out set was written for.
COURSES = [
    {"course_code": code, "course_title": title}
    for code, title in [
        ("CSE305", "Database Management Systems"),
        ("CSE316", "Operating Systems"),
        ("CSE326", "Computer Networks"),
        ("CSE331", "Design and Analysis of Algorithms"),
        ("CSE343", "Software Engineering"),
        ("CSE357", "Full Stack Development Lab"),
    ]
]


def menu() -> list[MenuEntry]:
    path = ROOT / "apps/mini_ums_api/src/mini_ums_api/conventions.yaml"
    return entries_from_catalogue(yaml.safe_load(path.read_text(encoding="utf-8")))


def detail_ok(name: str, expected: str, got: Intent, pages: list[MenuEntry]) -> bool:
    try:
        if name == "course":
            course = match_course(got.course, COURSES).course
            return course is not None and course["course_code"] == expected.replace(" ", "")
        if name == "day":
            return resolve_day(got.day, TODAY) == date.fromisoformat(expected)
        if name == "after":
            if expected == NOW:
                return got.after == NOW
            return resolve_after(got.after, datetime.combine(TODAY, time(8))) == time.fromisoformat(
                expected
            )
        if name == "page":
            entry = match_page(got.target or "", pages).entry
            return entry is not None and entry.id == expected
    except ValueError:  # the classifier's phrase didn't resolve to a day or time
        return False
    return bool(getattr(got, name) == expected)


@dataclass
class Scores:
    intent: dict[str, list[bool]] = field(default_factory=lambda: defaultdict(list))
    detail: dict[str, list[bool]] = field(default_factory=lambda: defaultdict(list))
    misses: list[tuple[str, str, str, str]] = field(default_factory=list)

    def intent_total(self) -> tuple[int, int]:
        flat = [ok for results in self.intent.values() for ok in results]
        return sum(flat), len(flat)

    def detail_total(self) -> tuple[int, int]:
        flat = [ok for results in self.detail.values() for ok in results]
        return sum(flat), len(flat)


async def score(items: list[dict[str, Any]]) -> Scores:
    rules, pages, out = RulesClassifier(), menu(), Scores()
    for u in items:
        said = u["text"]
        got = await rules.classify(said if detect(said) == "en" else to_working_form(said))
        right = got.intent == u["intent"]
        out.intent[u["lang"]].append(right)
        wrong = [] if right else [f"intent {got.intent}"]
        for name in DETAILS:
            if name in u:
                ok = right and detail_ok(name, str(u[name]), got, pages)
                out.detail[name].append(ok)
                if right and not ok:
                    wrong.append(f"{name} {getattr(got, 'target' if name == 'page' else name)!r}")
        if wrong:
            out.misses.append((u["lang"], said, u["intent"], "; ".join(wrong)))
    return out


async def section() -> tuple[str, dict[str, str]]:
    dev, held = await score(load("utterances")), await score(load("heldout"))
    lines = [
        "## 1. Understanding: intent and details",
        "",
        "Rules classifier with the language layer (no model), the assistant's own path. The "
        "development set is the one the word lists were tuned on; the held-out set was written "
        "separately and has not been used for tuning.",
        "",
        "| Language | Development set | Held-out set |",
        "| --- | --- | --- |",
    ]
    for lang, name in LANGS.items():
        d, h = dev.intent.get(lang, []), held.intent.get(lang, [])
        lines.append(
            f"| {name} | {pct(sum(d), len(d))} ({len(d)}) | {pct(sum(h), len(h))} ({len(h)}) |"
        )
    (d_ok, d_n), (h_ok, h_n) = dev.intent_total(), held.intent_total()
    lines += [
        f"| **All** | **{pct(d_ok, d_n)}** ({d_n}) | **{pct(h_ok, h_n)}** ({h_n}) |",
        "",
        "Details on the held-out set (a detail counts only when the intent is also right):",
        "",
        "| Detail | Correct | Accuracy |",
        "| --- | --- | --- |",
    ]
    for name in DETAILS:
        r = held.detail.get(name, [])
        if r:
            lines.append(f"| {name} | {sum(r)} / {len(r)} | {pct(sum(r), len(r))} |")
    t_ok, t_n = held.detail_total()
    lines.append(f"| **All details** | {t_ok} / {t_n} | **{pct(t_ok, t_n)}** |")
    if held.misses:
        lines += ["", "<details><summary>Held-out misses</summary>", ""]
        lines += ["| Language | Said | Expected | Wrong |", "| --- | --- | --- | --- |"]
        lines += [f"| {LANGS[lg]} | {s} | {e} | {w} |" for lg, s, e, w in held.misses]
        lines += ["", "</details>"]
    headline = {
        "Intent accuracy, held-out": pct(h_ok, h_n),
        "Detail accuracy, held-out": pct(t_ok, t_n),
    }
    return "\n".join(lines) + "\n", headline
