"""Evaluation harness (M7): datasets, metrics, a conversation simulator and the report.

uv run --all-packages python -m voiceserve_eval          # writes docs/eval/report.md
"""

import json
from importlib.resources import files
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]


def load(name: str) -> list[dict[str, Any]]:
    """One JSON object per line from datasets/<name>.jsonl."""
    raw = files("voiceserve_eval").joinpath(f"datasets/{name}.jsonl").read_text("utf-8")
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def pct(ok: int, n: int) -> str:
    return f"{ok / n:.0%}" if n else "–"
