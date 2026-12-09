"""Item 3: rulebook answers on the rag_qa set, and the retrieval ablation (D-042).

The shipped pipeline (BM25, the coverage gate, the quoted sentences) is scored end to end:
right section cited, quote containing the expected words, a wrong citation (the harmful case),
and falling back on questions the documents don't answer.

The ablation compares retrieval alone, without any threshold, so no cut-off is tuned on this
set: BM25, dense embeddings (a small multilingual model, run locally) and both fused by
reciprocal rank fusion. Dense needs the optional `ablation` extra:

    uv run --all-packages --extra ablation python -m voiceserve_eval
"""

from collections.abc import Callable
from typing import Any

from voiceserve_eval import load, pct
from voiceserve_language.detect import detect
from voiceserve_language.working_form import to_working_form
from voiceserve_rag.rulebook import Rulebook, Section, corpus

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
RRF_K = 60  # the usual constant from the RRF paper
Ranker = Callable[[str], list[Section]]


def asked(item: dict[str, Any]) -> str:
    q: str = item["question"]
    return q if detect(q) == "en" else to_working_form(q)


def right(item: dict[str, Any], section: Section) -> bool:
    return section.doc_id == item["doc"] and section.number in item["sections"]


def bm25_ranker(book: Rulebook) -> Ranker:
    return lambda q: [s for _, s in book.search(q, k=len(book.sections))]


def dense_ranker(sections: tuple[Section, ...]) -> Ranker | None:
    try:
        from fastembed import TextEmbedding  # optional: the `ablation` extra
    except ImportError:
        return None
    import numpy as np

    model = TextEmbedding(EMBEDDING_MODEL)
    texts = [f"{s.title}. {s.heading}. {s.text}" for s in sections]
    docs = np.asarray(list(model.embed(texts)), dtype=np.float64)
    docs /= np.linalg.norm(docs, axis=1, keepdims=True)

    def rank(q: str) -> list[Section]:
        v = np.asarray(next(iter(model.embed([q]))), dtype=np.float64)
        order = np.argsort(-(docs @ (v / np.linalg.norm(v))))
        return [sections[i] for i in order]

    return rank


def fused(*rankers: Ranker) -> Ranker:
    def rank(q: str) -> list[Section]:
        score: dict[Section, float] = {}
        for ranker in rankers:
            for i, s in enumerate(ranker(q)):
                score[s] = score.get(s, 0.0) + 1 / (RRF_K + i + 1)
        return sorted(score, key=lambda s: -score[s])

    return rank


def retrieval(ranker: Ranker, items: list[dict[str, Any]]) -> tuple[int, int, float]:
    """(hit@1, hit@3, mean reciprocal rank) over answerable questions."""
    h1 = h3 = 0
    rr = 0.0
    for item in items:
        ranked = ranker(asked(item))
        first = next((i for i, s in enumerate(ranked) if right(item, s)), None)
        if first is not None:
            h1, h3, rr = h1 + (first == 0), h3 + (first < 3), rr + 1 / (first + 1)
    return h1, h3, rr / len(items)


def section() -> tuple[str, dict[str, str]]:
    items = load("rag_qa")
    answerable = [i for i in items if i["doc"]]
    unanswerable = [i for i in items if not i["doc"]]
    book = Rulebook()
    cited = quoted = wrong = 0
    for item in answerable:
        answer = book.answer(asked(item))
        if answer is None:
            continue
        if right(item, answer.section):
            cited += 1
            quoted += item["must_contain"] in answer.quote
        else:
            wrong += 1
    fallback = sum(book.answer(asked(i)) is None for i in unanswerable)
    n, u = len(answerable), len(unanswerable)
    unsure = n - cited - wrong
    lines = [
        "## 3. Rulebook answers",
        "",
        f"{len(items)} questions ({n} answerable, {u} not answered by the three documents), "
        "including Hindi and Hinglish ones, which go through the language layer first.",
        "",
        "Shipped pipeline (BM25, coverage gate, quoted sentences):",
        "",
        "| Measure | Result |",
        "| --- | --- |",
        f"| Answerable: right section cited | {pct(cited, n)} ({cited}/{n}) |",
        f"| Answerable: quote contains the expected words | {pct(quoted, n)} ({quoted}/{n}) |",
        f"| Answerable: wrong section cited | {pct(wrong, n)} ({wrong}/{n}) |",
        f'| Answerable: said "not sure" | {pct(unsure, n)} ({unsure}/{n}) |',
        f'| Not answerable: correctly said "not sure" | {pct(fallback, u)} ({fallback}/{u}) |',
        "",
        "Retrieval ablation on the answerable questions (ranking only, no threshold):",
        "",
        "| Retriever | Hit@1 | Hit@3 | MRR |",
        "| --- | --- | --- | --- |",
    ]
    bm25 = bm25_ranker(book)
    rankers: list[tuple[str, Ranker]] = [("BM25 (shipped)", bm25)]
    dense = dense_ranker(corpus())
    if dense is not None:
        rankers += [("Dense embeddings", dense), ("Hybrid (BM25 + dense, RRF)", fused(bm25, dense))]
    for name, ranker in rankers:
        h1, h3, mrr = retrieval(ranker, answerable)
        lines.append(f"| {name} | {pct(h1, n)} | {pct(h3, n)} | {mrr:.2f} |")
    if dense is None:
        lines += ["", "Dense and hybrid rows need the `ablation` extra (see the module docstring)."]
    else:
        lines += ["", f"Dense model: `{EMBEDDING_MODEL}`, run locally on CPU."]
    headline = {
        "Rulebook: right section cited": pct(cited, n),
        "Rulebook: wrong section cited": pct(wrong, n),
        'Rulebook: correct "not sure"': pct(fallback, u),
    }
    return "\n".join(lines) + "\n", headline
