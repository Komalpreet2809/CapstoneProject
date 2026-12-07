"""Hindi, Hinglish and Punjabi -> the English working form the intent rules read (hybrid mode).

The brief's default strategy (`hybrid`, §8): understand in English, reply in the student's
language. This module does the understanding half without a model: phrases first (so "kaam
nahi kar raha" becomes "is not working" before single words are mapped), then single words,
then number words to digits. Words it doesn't know (course codes, names, English words in
mixed speech) pass through unchanged, so mixed sentences keep their English parts.

Assumption, recorded in decisions.md: "kal" means tomorrow. Students asking the assistant
about classes, exams or leave almost always mean the next day; "yesterday" is rare here.
"""

import re

from voiceserve_language.numbers import replace_number_words

# Multi-word phrases, longest first. Latin (Hinglish / romanised Punjabi) and native scripts.
PHRASES: list[tuple[str, str]] = [
    # broken things -> "is not working" (the complaint rules key on it)
    (r"kaam nahi? kar (raha|rahi|rahe)( hai| hain)?", "is not working"),
    (r"chal nahi? (raha|rahi|rahe)( hai)?", "is not working"),
    (r"kharab (hai|ho gaya|ho gayi|ho gaye)", "is broken"),
    (r"kam nahi kar reha", "is not working"),
    (r"काम नहीं कर (रहा|रही|रहे)( है| हैं)?", "is not working"),
    (r"खराब (है|हो गया|हो गई)", "is broken"),
    (r"ਕੰਮ ਨਹੀਂ ਕਰ (ਰਿਹਾ|ਰਹੀ)", "is not working"),
    # logging a complaint, in any word order
    (r"(complaint|shikayat|शिकायत|ਸ਼ਿਕਾਇਤ) (log|darj|register|file|दर्ज) "
     r"(karo|kar do|kardo|karni hai|karna hai|करो|कर दो|करनी है)", "log a complaint"),
    (r"(log|darj|register|file) (karo|kar do) (complaint|shikayat)", "log a complaint"),
    # hostel leave
    (r"(chutti|chhutti|छुट्टी|ਛੁੱਟੀ) (chahiye|chahidi|chahida|चाहिए|ਚਾਹੀਦੀ|ਚਾਹੀਦਾ|"
     r"apply karni hai|lena hai|leni hai)",
     "apply for leave"),
    (r"leave (apply|lagani|lagana) (karni|karna|karo|kar do)( hai)?", "apply for leave"),
    # questions
    (r"kitna baaki( hai)?|kitni baaki( hai)?|kinni baaki( aa)?|कितना बाकी|कितनी बाकी",
     "how much due"),
    (r"kitni hai|kitna hai|kitne hain|kitne hai|kinni aa|kinne aa|"
     r"कितनी है|कितना है|कितने हैं", "how much is"),
    (r"kya hain|kya hai|ki aa|क्या हैं|क्या है", "what is"),
    (r"kab hai|kado aa|कब है", "when is"),
    (r"kahan hai|kithe aa|कहाँ है|कहां है", "where is"),
    (r"day after tomorrow|parso|परसों|ਪਰਸੋਂ", "day after tomorrow"),
    (r"status kya hai|kya hua|ki hoya|क्या हुआ", "status"),
    # "<page> kholo / khol do / dikhao" -> "open <page>" (the verb comes last in Hindi)
    (r"(?P<page>\S.*?)\s+(?:kholo|khol do|kholdo|open karo|open kar do|dikhao|khol de|"
     r"खोलो|खोल दो|दिखाओ|ਖੋਲ੍ਹੋ|ਖੋਲ੍ਹ ਦਿਓ)(?:\s+.*)?$", r"open \g<page>"),
]  # fmt: skip

WORDS: dict[str, str] = {
    # people and possession
    "mera": "my", "meri": "my", "mere": "my", "mujhe": "me", "mainu": "me", "menu": "me",
    "मेरा": "my", "मेरी": "my", "मेरे": "my", "मुझे": "me", "ਮੇਰਾ": "my", "ਮੇਰੀ": "my",
    # the portal's things
    "hazri": "attendance", "haziri": "attendance", "haazri": "attendance",
    "attendence": "attendance", "हाजिरी": "attendance",
    "हाज़िरी": "attendance", "अटेंडेंस": "attendance", "उपस्थिति": "attendance",
    "ਹਾਜ਼ਰੀ": "attendance",
    "fees": "fee", "फीस": "fee", "शुल्क": "fee", "ਫੀਸ": "fee",
    "pariksha": "exam", "imtihan": "exam", "परीक्षा": "exam", "ਪ੍ਰੀਖਿਆ": "exam",
    "kaksha": "class", "class": "class", "क्लास": "class", "कक्षा": "class", "ਕਲਾਸ": "class",
    "classes": "classes", "क्लासें": "classes", "क्लासेस": "classes",
    "samay-sarini": "timetable", "टाइमटेबल": "timetable", "समय-सारणी": "timetable",
    "assignment": "assignment", "असाइनमेंट": "assignment", "ਅਸਾਈਨਮੈਂਟ": "assignment",
    "chutti": "leave", "chhutti": "leave", "छुट्टी": "leave", "ਛੁੱਟੀ": "leave",
    "shikayat": "complaint", "शिकायत": "complaint", "ਸ਼ਿਕਾਇਤ": "complaint",
    "pankha": "fan", "pankhe": "fan", "पंखा": "fan", "ਪੱਖਾ": "fan",
    "batti": "light", "bijli": "power", "बत्ती": "light", "लाइट": "light", "बिजली": "power",
    "nal": "tap", "nalka": "tap", "नल": "tap", "ਟੂਟੀ": "tap",
    "kamra": "room", "kamre": "room", "कमरा": "room", "कमरे": "room", "ਕਮਰਾ": "room",
    "seat": "seat", "सीट": "seat",
    # days
    "aaj": "today", "aj": "today", "आज": "today", "ਅੱਜ": "today",
    "kal": "tomorrow", "कल": "tomorrow", "ਕੱਲ੍ਹ": "tomorrow", "ਭਲਕੇ": "tomorrow",
    "somvar": "monday", "somwar": "monday", "सोमवार": "monday", "ਸੋਮਵਾਰ": "monday",
    "mangalvar": "tuesday", "mangalwar": "tuesday", "मंगलवार": "tuesday", "ਮੰਗਲਵਾਰ": "tuesday",
    "budhvar": "wednesday", "budhwar": "wednesday", "बुधवार": "wednesday", "ਬੁੱਧਵਾਰ": "wednesday",
    "guruvar": "thursday", "guruwar": "thursday", "veervar": "thursday", "गुरुवार": "thursday",
    "ਵੀਰਵਾਰ": "thursday",
    "shukravar": "friday", "shukrawar": "friday", "शुक्रवार": "friday", "ਸ਼ੁੱਕਰਵਾਰ": "friday",
    "shanivar": "saturday", "shaniwar": "saturday", "शनिवार": "saturday", "ਸ਼ਨੀਵਾਰ": "saturday",
    "ravivar": "sunday", "raviwar": "sunday", "itvaar": "sunday", "रविवार": "sunday",
    "ਐਤਵਾਰ": "sunday",
    "baad": "after", "ke baad": "after", "बाद": "after", "ਤੋਂ ਬਾਅਦ": "after",
    "agla": "next", "agli": "next", "agle": "next", "अगला": "next", "अगली": "next",
    "ਅਗਲਾ": "next", "ਅਗਲੀ": "next",
    # questions and answers
    "kitna": "how much", "kitni": "how much", "kitne": "how many", "कितना": "how much",
    "कितनी": "how much", "कितने": "how many", "ਕਿੰਨੀ": "how much", "ਕਿੰਨਾ": "how much",
    "kab": "when", "कब": "when", "kahan": "where", "कहाँ": "where", "kaun": "which",
    "कौन": "which", "konsi": "which", "kaunsi": "which", "कौनसी": "which",
    "sabse": "most", "सबसे": "most", "kam": "least", "कम": "least",
    "baaki": "due", "bacha": "due", "बाकी": "due", "ਬਾਕੀ": "due",
    "pending": "pending", "lambit": "pending",
    "status": "status", "स्थिति": "status", "स्टेटस": "status", "ਸਟੇਟਸ": "status",
    "niyam": "rules", "नियम": "rules", "ਨਿਯਮ": "rules", "हॉस्टल": "hostel", "ਹੋਸਟਲ": "hostel",
    "ਕਲਾਸਾਂ": "classes", "ਪੇਪਰ": "exam", "पेपर": "exam",
    "kholo": "open", "khol": "open", "खोलो": "open",
}  # fmt: skip

_COMPILED = [(re.compile(rf"(?<!\w)(?:{p})(?!\w)", re.IGNORECASE), r) for p, r in PHRASES]
_TOKEN = re.compile(r"[\wऀ-ॿ਀-੿'-]+|\s+|[^\w\s]")
# Hindi postpositions and fillers that carry no meaning for the rules.
_DROP = frozenset(
    (
        "ki ka ke ko hai hain ho tha thi se par pe mein me bhi toh yaar ji kya di da de nu "
        "aa hega hegi vich की का के को है हैं में से पर भी तो क्या ਦੀ ਦਾ ਦੇ ਨੂੰ ਹੈ "
    ).split()
)


def to_working_form(text: str) -> str:
    """'meri attendance kitni hai' -> 'my attendance how much is'."""
    out = text
    for pattern, replacement in _COMPILED:
        out = pattern.sub(replacement, out)
    pieces = []
    for match in _TOKEN.finditer(out):
        piece = match.group()
        low = piece.lower()
        if piece.isspace() or not piece.strip():
            pieces.append(" ")
        elif low in WORDS:
            pieces.append(WORDS[low])
        elif low in _DROP:
            continue
        else:
            pieces.append(piece)
    return re.sub(r"\s+", " ", replace_number_words("".join(pieces))).strip()
