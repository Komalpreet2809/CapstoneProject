"""Spoken numbers -> digits (brief §8 normalisers): room numbers and request numbers.

"chaar sau baarah" -> 412, "four one two" -> 412, "ek do teen" -> 123, "ਚਾਰ ਸੌ ਬਾਰਾਂ" -> 412.
Two shapes are understood:
- a run of single digits ("one zero zero one nine", "ek shunya shunya ek nau"): concatenated;
- a compound number (Hindi/Punjabi/English "four hundred twelve", "chaar sau baarah").
"""

import re

# Hindi 0-99 in common romanisations; Devanagari forms follow.
_HI_UNITS = [
    "shunya", "ek", "do", "teen", "chaar", "paanch", "chhe", "saat", "aath", "nau", "das",
    "gyaarah", "baarah", "terah", "chaudah", "pandrah", "solah", "satrah", "athaarah", "unnees",
    "bees", "ikkees", "baees", "teees", "chaubees", "pachchees", "chhabbees", "sattaees",
    "atthaaees", "untees", "tees", "ikattees", "battees", "taintees", "chauntees", "paintees",
    "chhattees", "saintees", "adtees", "untaalees", "chaalees", "iktaalees", "bayaalees",
    "taintaalees", "chavaalees", "paintaalees", "chhiyaalees", "saintaalees", "adtaalees",
    "unchaas", "pachaas", "ikyaavan", "baavan", "tirpan", "chauvan", "pachpan", "chhappan",
    "sattaavan", "atthaavan", "unsath", "saath", "iksath", "baasath", "tirsath", "chausath",
    "painsath", "chhiyaasath", "sadsath", "adsath", "unhattar", "sattar", "ikhattar",
    "bahattar", "tihattar", "chauhattar", "pachhattar", "chhihattar", "sathattar", "athhattar",
    "unaasi", "assi", "ikyaasi", "bayaasi", "tiraasi", "chauraasi", "pachaasi", "chhiyaasi",
    "sattaasi", "atthaasi", "navaasi", "nabbe", "ikyaanave", "baanave", "tiraanave",
    "chauraanave", "pachaanave", "chhiyaanave", "sattaanave", "atthaanave", "ninyaanave",
]  # fmt: skip
_HI_DEVANAGARI_DIGITS = ["शून्य", "एक", "दो", "तीन", "चार", "पांच", "छह", "सात", "आठ", "नौ", "दस"]
_PA_GURMUKHI_DIGITS = ["ਸਿਫ਼ਰ", "ਇੱਕ", "ਦੋ", "ਤਿੰਨ", "ਚਾਰ", "ਪੰਜ", "ਛੇ", "ਸੱਤ", "ਅੱਠ", "ਨੌਂ", "ਦਸ"]
_EN_UNITS = [
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen",
    "nineteen",
]  # fmt: skip
_EN_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
            "eighty": 80, "ninety": 90}  # fmt: skip

VALUES: dict[str, int] = {}
for i, w in enumerate(_HI_UNITS):
    VALUES[w] = i
for i, w in enumerate(_HI_DEVANAGARI_DIGITS):
    VALUES[w] = i
for i, w in enumerate(_PA_GURMUKHI_DIGITS):
    VALUES[w] = i
for i, w in enumerate(_EN_UNITS):
    VALUES[w] = i
VALUES.update(_EN_TENS)
# Common alternative spellings of the same numbers.
VALUES.update({
    "char": 4, "panch": 5, "chah": 6, "chhah": 6, "che": 6, "chhey": 6, "sat": 7, "ath": 8,
    "athh": 8, "barah": 12, "baara": 12, "baaraan": 12, "gyarah": 11,
    "pandra": 15, "solha": 16, "sola": 16, "oh": 0, "nil": 0, "sifar": 0, "teeni": 3,
    "bara": 12, "ਬਾਰਾਂ": 12, "बारह": 12, "ग्यारह": 11,
})  # fmt: skip
HUNDRED = {"sau", "hundred", "सौ", "ਸੌ", "so"}
THOUSAND = {"hazaar", "hazar", "thousand", "हज़ार", "हजार", "ਹਜ਼ਾਰ"}
_TOKEN = re.compile(r"[\wऀ-ॿ਀-੿']+")


def words_to_number(phrase: str) -> int | None:
    """Return the number a phrase of number words says, or None if it isn't one."""
    tokens = [t.lower() for t in _TOKEN.findall(phrase) if t.lower() not in {"and", "aur"}]
    if not tokens or any(t not in VALUES and t not in HUNDRED | THOUSAND for t in tokens):
        return None
    values = [VALUES.get(t) for t in tokens]
    # A run of single digits: "one zero zero one nine" / "ek do teen".
    if len(tokens) > 1 and all(v is not None and v <= 9 for v in values):
        return int("".join(str(v) for v in values))
    total, current = 0, 0
    for t in tokens:
        if t in THOUSAND:
            total += max(current, 1) * 1000
            current = 0
        elif t in HUNDRED:
            current = max(current, 1) * 100
        else:
            current += VALUES[t]
    return total + current


def replace_number_words(text: str) -> str:
    """Rewrite every run of number words in a sentence as digits."""

    def is_number_word(token: str) -> bool:
        t = token.lower()
        return t in VALUES or t in HUNDRED or t in THOUSAND

    tokens = list(_TOKEN.finditer(text))
    out, last, i = [], 0, 0
    while i < len(tokens):
        if not is_number_word(tokens[i].group()):
            i += 1
            continue
        j = i
        while j < len(tokens) and is_number_word(tokens[j].group()):
            j += 1
        run = tokens[i:j]
        # Lone "do"/"ek"/"so"/"teen" are everyday words too: only a run of two or more counts,
        # or a single word that can't be anything but a number.
        if len(run) >= 2 or run[0].group().lower() not in _AMBIGUOUS:
            number = words_to_number(" ".join(t.group() for t in run))
            if number is not None:
                out += [text[last : run[0].start()], str(number)]
                last = run[-1].end()
        i = j
    out.append(text[last:])
    return "".join(out)


# Number words that are also everyday words in English or Hinglish.
_AMBIGUOUS = frozenset({"do", "ek", "so", "sat", "one", "oh", "nil", "che", "sola", "teen",
                        "bara", "ath", "das", "ten", "saath", "assi", "bees"})  # fmt: skip
