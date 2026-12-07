"""Table-driven tests for the language layer (brief §8, §14: mandatory for normalisers)."""

import pytest

from voiceserve_language.detect import SessionLanguage, detect, requested_language
from voiceserve_language.numbers import replace_number_words, words_to_number
from voiceserve_language.working_form import to_working_form


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("What is my attendance?", "en"),
        ("open fee dashboard", "en"),
        ("meri attendance kitni hai", "hinglish"),
        ("kal ki classes kya hain", "hinglish"),
        ("fees kitni baaki hai", "hinglish"),
        ("मेरी अटेंडेंस कितनी है", "hi"),
        ("ਮੇਰੀ ਹਾਜ਼ਰੀ ਕਿੰਨੀ ਹੈ", "pa"),
        ("mainu dasso meri fees kinni aa", "pa"),
        ("haan", "hinglish"),
        ("mera fee dashboard kholo", "hinglish"),
        ("open fee dashboard na", "en"),
        ("", "en"),
    ],
)
def test_detect(text: str, lang: str) -> None:
    assert detect(text) == lang


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("Hindi mein bolo", "hi"),
        ("Hinglish mein bolo", "hinglish"),
        ("please reply in English", "en"),
        ("Punjabi vich gall karo bolo", "pa"),
        ("what is hindi for fee", None),
    ],
)
def test_requested_language(text: str, lang: str | None) -> None:
    assert requested_language(text) == lang


def test_session_language_switches_after_two_turns() -> None:
    s = SessionLanguage()
    assert s.observe("meri attendance kitni hai") == "en"  # one turn is not enough
    assert s.observe("kal ki classes kya hain") == "hinglish"  # second in a row: switch
    assert s.observe("What is my attendance?") == "hinglish"  # one English turn: stays
    assert s.observe("fees kitni baaki hai") == "hinglish"  # streak broken
    assert s.observe("Hindi mein bolo") == "hi"  # an explicit request switches at once


@pytest.mark.parametrize(
    ("phrase", "number"),
    [
        ("chaar sau baarah", 412),
        ("four hundred twelve", 412),
        ("four one two", 412),
        ("ek do teen", 123),
        ("one zero zero one nine", 10019),
        ("ek shunya shunya ek nau", 10019),
        ("do sau saat", 207),
        ("एक सौ अठारह", None),  # Devanagari compounds beyond the digits aren't covered yet
        ("चार सौ बारह", 412),
        ("ਚਾਰ ਸੌ ਬਾਰਾਂ", 412),
        ("pachaas", 50),
        ("twenty one", 21),
        ("fan", None),
    ],
)
def test_words_to_number(phrase: str, number: int | None) -> None:
    assert words_to_number(phrase) == number


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("room chaar sau baarah", "room 412"),
        ("request one zero zero one nine", "request 10019"),
        ("do you have classes", "do you have classes"),  # lone "do" is a word, not 2
        ("teen classes", "teen classes"),
    ],
)
def test_replace_number_words(text: str, expected: str) -> None:
    assert replace_number_words(text) == expected


@pytest.mark.parametrize(
    ("said", "working"),
    [
        ("meri attendance kitni hai", "my attendance how much is"),
        ("kal ki classes kya hain", "tomorrow classes what is"),
        ("fees kitni baaki hai", "fee how much due"),
        ("mera hostel fee kitna baaki hai", "my hostel fee how much due"),
        ("pankha kaam nahi kar raha mere kamre mein", "fan is not working my room"),
        ("chutti chahiye shukravar se ravivar tak", "apply for leave friday sunday tak"),
        ("CSE326 mein meri hazri kitni hai", "CSE326 my attendance how much is"),
        ("मेरी अटेंडेंस कितनी है", "my attendance how much is"),
        ("कल की क्लासें क्या हैं", "tomorrow classes what is"),
        ("मेरी फीस कितनी बाकी है", "my fee how much due"),
        ("ਮੇਰੀ ਹਾਜ਼ਰੀ ਕਿੰਨੀ ਹੈ", "my attendance how much"),
        ("room chaar sau baarah ka pankha kharab hai", "room 412 fan is broken"),
        ("mera fee dashboard kholo", "open my fee dashboard"),
        ("hostel leave wala page khol do na", "open hostel leave wala page"),
        ("फीस डैशबोर्ड खोलो", "open fee डैशबोर्ड"),
    ],
)
def test_working_form(said: str, working: str) -> None:
    assert to_working_form(said) == working
