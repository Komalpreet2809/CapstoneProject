"""Item 2: the escalation check (rule 8) on a labelled set of conversations.

Each item replays its turns through a fresh `Tracker`; only the last turn's decision is scored.
Reported: precision and recall of "escalate", the false-alarm rate on calm conversations,
recall per reason (escalating for the right reason), and the confusion between reasons.
The set was written without access to the word lists; misses are reported, not tuned away.
"""

from collections import Counter, defaultdict
from typing import Any

from voiceserve_eval import load, pct
from voiceserve_sentiment.frustration import Tracker

REASONS = ("safety", "asked_human", "frustration", "repeated_failures")


def decide(item: dict[str, Any]) -> str | None:
    tracker = Tracker()
    decision = None
    for turn in item["turns"]:
        decision = tracker.observe(turn["said"], turn["failed"])
    assert decision is not None, item["id"]
    return decision.reason if decision.escalate else None


def section() -> tuple[str, dict[str, str]]:
    items = load("frustration")
    pairs = [(item["reason"], decide(item), item) for item in items]
    tp = sum(want is not None and got is not None for want, got, _ in pairs)
    fp = sum(want is None and got is not None for want, got, _ in pairs)
    fn = sum(want is not None and got is None for want, got, _ in pairs)
    calm = sum(want is None for want, _, _ in pairs)
    precision, recall = pct(tp, tp + fp), pct(tp, tp + fn)
    confusion: dict[str, Counter[str]] = defaultdict(Counter)
    for want, got, _ in pairs:
        confusion[want or "none"][got or "none"] += 1
    cols = (*REASONS, "none")
    lines = [
        "## 2. Escalation to staff",
        "",
        f"{len(items)} labelled conversations ({calm} that should not escalate), replayed "
        "through the frustration tracker; the last turn is scored.",
        "",
        "| Measure | Result |",
        "| --- | --- |",
        f"| Precision (escalations that were right to escalate) | {precision} ({tp}/{tp + fp}) |",
        f"| Recall (conversations that needed a person and got one) | {recall} ({tp}/{tp + fn}) |",
        f"| False alarms on calm conversations | {pct(fp, calm)} ({fp}/{calm}) |",
        "",
        "Rows: expected reason; columns: what the tracker decided.",
        "",
        "| Expected \\ Got | " + " | ".join(cols) + " |",
        "| --- |" + " --- |" * len(cols),
    ]
    for want in cols:
        if confusion.get(want):
            lines.append(f"| {want} | " + " | ".join(str(confusion[want][g]) for g in cols) + " |")
    wrong = [(item, want, got) for want, got, item in pairs if want != got]
    if wrong:
        lines += ["", "<details><summary>Disagreements</summary>", "",
                  "| Last turn said | Expected | Got |", "| --- | --- | --- |"]  # fmt: skip
        lines += [
            f"| {item['turns'][-1]['said']} | {want or 'none'} | {got or 'none'} |"
            for item, want, got in wrong
        ]
        lines += ["", "</details>"]
    headline = {
        "Escalation precision": precision,
        "Escalation recall": recall,
        "False alarms (calm)": pct(fp, calm),
    }
    return "\n".join(lines) + "\n", headline
