import pytest

from orchestrator.confirm import parse_confirmation

CASES = [
    # clear yes, in several ways
    ("yes", "yes"),
    ("Yes please", "yes"),
    ("yeah go ahead", "yes"),
    ("confirm", "yes"),
    ("okay", "yes"),
    ("haan", "yes"),
    ("ji haan", "yes"),
    ("theek hai", "yes"),
    ("bilkul", "yes"),
    ("ho jaye", "yes"),
    # clear no
    ("no", "no"),
    ("cancel it", "no"),
    ("don't", "no"),
    ("nahi", "no"),
    ("never mind", "no"),
    # change
    ("change the room", "change"),
    ("wait, that's wrong", "change"),
    ("actually make it room 214", "change"),
    ("no wait", "change"),
    # never a yes: silence, unclear, mixed
    ("", None),
    ("   ", None),
    (None, None),
    ("hmm", None),
    ("what?", None),
    ("yes no", None),
    ("the fan is still broken", None),
    ("yesterday", None),  # "yes" inside another word doesn't count
    ("nowhere", None),
    # a yes word under "not" is never a yes (found by the M7 simulator)
    ("not sure", None),
    ("I'm not really sure", None),
    ("not right now", None),
    ("that's not correct", None),
    ("why not, go ahead", "yes"),  # "not" there doesn't negate the yes
]


@pytest.mark.parametrize(("text", "expected"), CASES)
def test_parse_confirmation(text: str | None, expected: str | None) -> None:
    assert parse_confirmation(text) == expected
