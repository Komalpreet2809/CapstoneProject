"""Rulebook answers from policy documents, with a citation every time (brief §5, Learn).

- Ingest: each policy document is split at its numbered sections (section-aware chunking).
- Retrieve: BM25 over the sections, with the document title and section heading counted
  twice so "hostel visitors" finds Hostel Rules § Visitors. Pure Python, no model: the brief's
  vector + full-text + re-rank pipeline is the M7 ablation once an embedding model is chosen.
- Answer: the one or two sentences of the best section that share the most words with the
  question, quoted word for word, with document name, section and date. Nothing is generated,
  so every number comes from the document.
- Not sure: when the best section covers too little of the question, return no answer; the
  caller says "I'm not sure" and offers an RMS request.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from functools import cache
from importlib.resources import files

_WORD = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    "a an the of to in on for at by is are was be been it its this that these those i me my "
    "we our you your do does did can could may might must should will would what which who "
    "whom when where why how there their them they he she his her or and not no if as with "
    "from than then so any all each every about into up out more most such per tell please "
    "rule rules policy policies university univra student students much many need needs know "
    "get got there's what's".split()
)


# Word forms that mean the same thing here, mapped to one form. An explicit table keeps every
# match explainable (and testable) where a general stemmer would guess.
EQUIVALENT = {
    "attendance": "attend", "attended": "attend", "attending": "attend",
    "condonation": "condone", "condoned": "condone", "condoning": "condone",
    "eligibility": "eligible", "required": "require", "requirement": "require",
    "needed": "need", "wrongly": "wrong", "incorrect": "wrong", "incorrectly": "wrong",
    "timings": "time", "timing": "time", "intime": "time", "visiting": "visit",
    "visitors": "visitor", "allowed": "allow", "permitted": "allow", "exams": "examination",
    "exam": "examination", "fees": "fee", "charges": "fee", "marks": "mark",
    "reappear": "re-appear", "late": "late", "later": "late", "kettles": "kettle",
}  # fmt: skip


def _stem(word: str) -> str:
    if word in EQUIVALENT:
        return EQUIVALENT[word]
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > len(suffix) + 3 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


_JOIN = (
    (re.compile(r"\bwi[- ]?fi\b", re.I), "wifi"),
    (re.compile(r"\bin[- ]time\b", re.I), "intime"),
    (re.compile(r"\bre[- ]appear\b", re.I), "reappear"),
    (re.compile(r"\bend[- ]term\b", re.I), "endterm"),
)


def terms(text: str) -> list[str]:
    for pattern, joined in _JOIN:
        text = pattern.sub(joined, text)
    return [_stem(w) for w in _WORD.findall(text.lower()) if w not in _STOP]


@dataclass(frozen=True)
class Section:
    doc_id: str
    title: str
    issued: date
    number: str
    heading: str
    text: str

    @property
    def citation(self) -> str:
        return f"{self.title}, section {self.number} ({self.heading}), {self.date_words}"

    @property
    def date_words(self) -> str:
        return f"{self.issued.day} {self.issued:%B %Y}"

    def index_terms(self) -> list[str]:
        # Title and heading are counted twice: they say what the section is about.
        return terms(f"{self.title} {self.heading} " * 2 + self.text)


@dataclass(frozen=True)
class Answer:
    section: Section
    quote: str
    score: float
    coverage: float


_FRONT = re.compile(r"^---\n(.*?)\n---\n", re.S)
_SECTION = re.compile(r"^## (\d+)\. (.+?)\n+(.+?)(?=^## |\Z)", re.S | re.M)
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
_QUANTITY = re.compile(
    r"\b(minimum|maximum|how (much|many|long|early|late)|what time|when|fee|fine|mark|"
    r"percent|hours?|days?|timings?)\b",
    re.IGNORECASE,
)
_DIGIT = re.compile(r"\d")


def parse(doc_id: str, markdown: str) -> list[Section]:
    front = _FRONT.match(markdown)
    if not front:
        raise ValueError(f"{doc_id}: missing front matter")
    meta = dict(line.split(": ", 1) for line in front.group(1).splitlines())
    issued = date.fromisoformat(meta["issued"])
    return [
        Section(doc_id, meta["title"], issued, m[1], m[2].strip(), " ".join(m[3].split()))
        for m in _SECTION.finditer(markdown[front.end() :])
    ]


@cache
def corpus() -> tuple[Section, ...]:
    folder = files("voiceserve_rag").joinpath("docs")
    sections: list[Section] = []
    for f in sorted(folder.iterdir(), key=lambda f: f.name):
        if f.name.endswith(".md"):
            sections += parse(f.name.removesuffix(".md"), f.read_text(encoding="utf-8"))
    return tuple(sections)


class Rulebook:
    """BM25 (k1=1.2, b=0.75) over sections, then sentence selection within the best one."""

    MIN_COVERAGE = 0.6  # share of the question's terms the best section must contain
    MIN_SCORE = 2.0

    def __init__(self, sections: tuple[Section, ...] | None = None) -> None:
        self.sections = sections if sections is not None else corpus()
        self._docs = [Counter(s.index_terms()) for s in self.sections]
        self._lengths = [sum(d.values()) for d in self._docs]
        self._avg = sum(self._lengths) / max(len(self._lengths), 1)
        df: Counter[str] = Counter()
        for d in self._docs:
            df.update(d.keys())
        n = len(self._docs)
        self._idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def search(self, question: str, k: int = 3) -> list[tuple[float, Section]]:
        q = terms(question)
        scored = []
        for i, d in enumerate(self._docs):
            s = 0.0
            for t in q:
                if t in d:
                    tf = d[t]
                    s += (
                        self._idf[t]
                        * tf
                        * 2.2
                        / (tf + 1.2 * (0.25 + 0.75 * self._lengths[i] / self._avg))
                    )
            scored.append((s, self.sections[i]))
        scored.sort(key=lambda p: -p[0])
        return scored[:k]

    def answer(self, question: str) -> Answer | None:
        q = set(terms(question))
        if not q:
            return None
        (score, best), *_ = self.search(question, k=1)
        covered = len(q & set(best.index_terms())) / len(q)
        if score < self.MIN_SCORE or covered < self.MIN_COVERAGE:
            return None
        sentences = _SENTENCE.split(best.text)
        wants_number = bool(_QUANTITY.search(question))
        ranked = sorted(
            range(len(sentences)),
            key=lambda i: (
                -len(q & set(terms(sentences[i]))),
                # "what is the minimum/fee/time..." -> prefer the sentence that has the number
                not (wants_number and _DIGIT.search(sentences[i])),
                i,
            ),
        )
        keep = [ranked[0]]
        # The runner-up sentence too, only if it also answers part of the question.
        if len(ranked) > 1 and q & set(terms(sentences[ranked[1]])):
            keep.append(ranked[1])
        quote = " ".join(sentences[i] for i in sorted(keep))
        return Answer(best, quote, round(score, 2), round(covered, 2))
