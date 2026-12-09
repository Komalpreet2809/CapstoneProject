"""Run every evaluation and write docs/eval/report.md (item 5).

uv run --all-packages python -m voiceserve_eval                    # free, offline
uv run --all-packages --extra ablation python -m voiceserve_eval   # + dense retrieval
"""

import asyncio
import sys
from datetime import date

from voiceserve_eval import ROOT, frustration, intents, rag, simulator

OUT = ROOT / "docs" / "eval" / "report.md"

GAPS = [
    (
        "Speech recognition accuracy (word error rate) per language",
        "Recorded speech from volunteer students (consent question open with the supervisor) "
        "and the paid speech-to-text provider",
    ),
    (
        "Time to first audio with real speech providers (target p50 < 1.0 s)",
        "Provider keys and the daily budget; the replay-mode figure is 0.62 s (plan.md, M3)",
    ),
    (
        "LLM intent classifier vs the free rules",
        "An LLM key and the daily budget; the same held-out set can be reused unchanged",
    ),
    ("Spoken Hindi and Punjabi replies", "An Indian-language text-to-speech voice"),
]
NOT_MEASURED = "\n".join(
    ["## 6. Not measured yet, and why", "", "| Measure | Needs |", "| --- | --- |"]
    + [f"| {measure} | {needs} |" for measure, needs in GAPS]
    + [""]
)

LIMITS = """\
## 7. How to read these numbers

- **Synthetic test data.** Every set here is written text, not speech from real students. The
  held-out sets were written without access to the classifier's word lists or the retriever,
  and have not been used for tuning; keep it that way, or they stop being held-out.
- **The simulator uses a fake portal** shaped like the Mini UMS API (docs/api/openapi.json). It
  measures the assistant's logic, not the API or the database, which have their own tests.
- **Small sets.** With 40 utterances per language, one utterance is 2.5 points; read
  differences of a few points as noise.
"""


async def build() -> str:
    parts = [
        await intents.section(),
        frustration.section(),
        rag.section(),
        await simulator.section(),
    ]
    summary = ["| Measure | Result |", "| --- | --- |"]
    for _, headline in parts:
        summary += [f"| {k} | {v} |" for k, v in headline.items()]
    return "\n".join(
        [
            "# VoiceServe evaluation report",
            "",
            f"Generated {date.today().isoformat()} by `python -m voiceserve_eval`. Free and "
            "offline: rules classifier, no paid provider. Re-run after any change to the "
            "assistant; the numbers below are this file's only source.",
            "",
            "## Summary",
            "",
            *summary,
            "",
            "Target in the project brief (§13): intent accuracy ≥ 92%.",
            "",
            *(text for text, _ in parts),
            NOT_MEASURED,
            LIMITS,
        ]
    )


def main() -> None:
    text = asyncio.run(build())
    if "--stdout" in sys.argv:
        print(text)
        return
    OUT.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
