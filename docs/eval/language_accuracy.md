# Intent accuracy by language

Generated 2026-12-07 by `python -m voiceserve_eval.language_accuracy`. Free rules classifier with the language layer (no model). Text utterances written by the team, not recorded speech; see the module docstring for limits.

| Language | Utterances | Correct | Accuracy |
| --- | --- | --- | --- |
| English | 17 | 17 | 100% |
| Hinglish (Latin) | 17 | 17 | 100% |
| Hindi (Devanagari) | 10 | 10 | 100% |
| Punjabi (Gurmukhi + romanised) | 8 | 8 | 100% |
| **All** | 52 | 52 | **100%** |

Target (brief §13): intent accuracy ≥ 92%.

**Read with care:** this is a development set. Its first run (2026-12-07) scored 92% (Hindi 80%, Punjabi 75%); the four misses were missing words (स्टेटस, नियम, ਕਲਾਸਾਂ, ਚਾਹੀਦੀ), which were then added. A held-out set of recorded volunteer speech is the real measure (M7).
