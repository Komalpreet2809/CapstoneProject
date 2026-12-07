"""Rulebook Q&A set: answerable questions must cite the right section; unanswerable ones must
fall back. This doubles as the seed of the brief's rag_qa set (M7 grows it to 100)."""

import pytest

from voiceserve_rag.rulebook import Rulebook, corpus, parse, terms

# (question, document, section, words the quote must contain)
ANSWERABLE = [
    ("What is the minimum attendance required?", "attendance-policy", "2", "75 percent"),
    ("How much attendance do I need in each course?", "attendance-policy", "2", "75 percent"),
    (
        "What happens if my attendance is below 75 percent?",
        "attendance-policy",
        "3",
        "not eligible",
    ),
    ("Can a shortfall in attendance be condoned?", "attendance-policy", "3|4", "condoned"),
    ("How do I apply for duty leave?", "attendance-policy", "5", "within 7 days"),
    ("Does duty leave count as attendance?", "attendance-policy", "5", "counted as attendance"),
    ("When should I submit my medical certificate?", "attendance-policy", "6", "5 working days"),
    ("What if I come late to class?", "attendance-policy", "7", "10 minutes"),
    ("My attendance is marked wrong, what should I do?", "attendance-policy", "8", "RMS request"),
    ("How are theory courses assessed?", "examination-policy", "1", "30 percent"),
    ("Who is eligible for the end-term examination?", "examination-policy", "2", "75 percent"),
    ("When can I download my admit card?", "examination-policy", "3", "7 days"),
    ("What time should I reach the examination hall?", "examination-policy", "4", "30 minutes"),
    ("Are mobile phones allowed in the exam hall?", "examination-policy", "4", "Mobile phones"),
    ("What is the passing mark?", "examination-policy", "6", "40 percent"),
    ("What is the fee for the re-appear examination?", "examination-policy", "7", "1,000 rupees"),
    ("How do I apply for re-evaluation?", "examination-policy", "8", "within 7 days"),
    ("What is the hostel in-time?", "hostel-rules", "1", "10 PM"),
    ("How early must I apply for hostel leave?", "hostel-rules", "2", "24 hours"),
    ("What are the visiting hours for visitors?", "hostel-rules", "3", "4 PM to 7 PM"),
    ("What are the mess timings for dinner?", "hostel-rules", "4", "7:30 PM"),
    ("Can I keep an electric kettle in my room?", "hostel-rules", "5", "kettles"),
    ("What is the fine for late entry?", "hostel-rules", "8", "500 rupees"),
    ("How do I report ragging?", "hostel-rules", "7", "anti-ragging helpline"),
]

UNANSWERABLE = [
    "What is the Wi-Fi password?",
    "Who is the vice chancellor?",
    "Can I bring my pet dog to campus?",
    "What is the capital of France?",
    "When is the placement drive for Google?",
    "Tell me a joke",
]


@pytest.fixture(scope="module")
def book() -> Rulebook:
    return Rulebook()


@pytest.mark.parametrize(("question", "doc", "section", "must"), ANSWERABLE)
def test_answerable_questions_cite_the_right_section(
    book: Rulebook, question: str, doc: str, section: str, must: str
) -> None:
    answer = book.answer(question)
    assert answer is not None, question
    assert answer.section.doc_id == doc, answer.section.heading
    assert answer.section.number in section.split("|"), answer.section.heading
    assert must in answer.quote


@pytest.mark.parametrize("question", UNANSWERABLE)
def test_unanswerable_questions_fall_back(book: Rulebook, question: str) -> None:
    assert book.answer(question) is None


def test_quotes_are_verbatim_from_the_document(book: Rulebook) -> None:
    for question, *_ in ANSWERABLE:
        answer = book.answer(question)
        assert answer is not None
        for sentence in answer.quote.split(". "):
            assert sentence.rstrip(".") in answer.section.text


def test_corpus_shape() -> None:
    sections = corpus()
    assert {s.doc_id for s in sections} == {
        "attendance-policy",
        "examination-policy",
        "hostel-rules",
    }
    assert len(sections) == 24
    assert sections[0].citation == "Attendance Policy, section 1 (Scope), 1 July 2026"


def test_parse_requires_front_matter() -> None:
    with pytest.raises(ValueError):
        parse("x", "## 1. Heading\n\nText.")


def test_terms() -> None:
    assert terms("What are the visiting hours for visitors?") == ["visit", "hour", "visitor"]
