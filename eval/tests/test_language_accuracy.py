"""Regression guard: per-language intent accuracy on the development set stays at target."""

from voiceserve_eval.language_accuracy import score


async def test_every_language_meets_the_target() -> None:
    hits, misses = await score()
    for lang, results in hits.items():
        assert sum(results) / len(results) >= 0.92, (lang, misses)
