"""Per-language intent accuracy on the labelled utterance set (M5 done-when; brief §13).

Runs each utterance through the same path the assistant uses: language detection, the English
working form for non-English turns, then the free rules classifier. Writes a markdown table
to docs/eval/language_accuracy.md (or prints it with --stdout).

The set is text written by the developers, not recorded speech: it measures understanding,
not speech recognition. M7 replaces it with volunteer recordings and adds WER.

    uv run --all-packages python -m voiceserve_eval.language_accuracy
"""

import argparse
import asyncio
import json
from collections import defaultdict
from datetime import date
from importlib.resources import files
from pathlib import Path

from orchestrator.intent import RulesClassifier
from voiceserve_language.detect import detect
from voiceserve_language.working_form import to_working_form

LANG_NAMES = {"en": "English", "hinglish": "Hinglish (Latin)", "hi": "Hindi (Devanagari)",
              "pa": "Punjabi (Gurmukhi + romanised)"}  # fmt: skip
OUT = Path(__file__).resolve().parents[3] / "docs" / "eval" / "language_accuracy.md"


def load() -> list[dict[str, str]]:
    raw = files("voiceserve_eval").joinpath("datasets/utterances.jsonl").read_text("utf-8")
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


async def score() -> tuple[dict[str, list[bool]], list[tuple[str, str, str, str]]]:
    rules = RulesClassifier()
    hits: dict[str, list[bool]] = defaultdict(list)
    misses: list[tuple[str, str, str, str]] = []
    for u in load():
        said = u["text"]
        text = said if detect(said) == "en" else to_working_form(said)
        got = (await rules.classify(text)).intent
        hits[u["lang"]].append(got == u["intent"])
        if got != u["intent"]:
            misses.append((u["lang"], said, u["intent"], got))
    return hits, misses


def report(hits: dict[str, list[bool]], misses: list[tuple[str, str, str, str]]) -> str:
    lines = [
        "# Intent accuracy by language",
        "",
        f"Generated {date.today().isoformat()} by `python -m voiceserve_eval.language_accuracy`. "
        "Free rules classifier with the language layer (no model). Text utterances written by "
        "the team, not recorded speech; see the module docstring for limits.",
        "",
        "| Language | Utterances | Correct | Accuracy |",
        "| --- | --- | --- | --- |",
    ]
    total_n = total_ok = 0
    for lang in ("en", "hinglish", "hi", "pa"):
        results = hits.get(lang, [])
        n, ok = len(results), sum(results)
        total_n, total_ok = total_n + n, total_ok + ok
        lines.append(f"| {LANG_NAMES[lang]} | {n} | {ok} | {ok / n:.0%} |" if n else "")
    lines.append(f"| **All** | {total_n} | {total_ok} | **{total_ok / total_n:.0%}** |")
    lines += [
        "",
        "Target (brief §13): intent accuracy ≥ 92%.",
        "",
        "**Read with care:** this is a development set. Its first run (2026-12-07) scored 92% "
        "(Hindi 80%, Punjabi 75%); the four misses were missing words (स्टेटस, नियम, ਕਲਾਸਾਂ, "
        "ਚਾਹੀਦੀ), which were then added. A held-out set of recorded volunteer speech is the "
        "real measure (M7).",
        "",
    ]
    if misses:
        lines += [
            "## Misses",
            "",
            "| Language | Said | Expected | Got |",
            "| --- | --- | --- | --- |",
        ]
        lines += [f"| {LANG_NAMES[lang]} | {s} | {e} | {g} |" for lang, s, e, g in misses]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--stdout", action="store_true", help="print instead of writing the file")
    args = parser.parse_args()
    text = report(*asyncio.run(score()))
    if args.stdout:
        print(text)
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
