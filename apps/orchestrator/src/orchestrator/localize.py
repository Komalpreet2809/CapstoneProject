"""Replies in the student's language (M5 part 2, brief §8: hybrid = reply in their language).

Every reply is built from English templates (replies.py). Each English sentence shape has a
Hindi (Devanagari) and a Hinglish (romanised Hindi) template here; the values captured from the
English sentence (amounts, counts, course names, dates, IDs) are carried over unchanged, so a
translated reply contains exactly the numbers the tool returned (rule 4). Day and time phrases
inside captured values are translated by `_fragment`.

A sentence with no template stays in English: never a guess. Punjabi replies fall back to
English for now (decisions.md D-041).
"""

import re
from collections.abc import Callable

Templates = dict[str, str]  # language -> template with {group} placeholders

WEEKDAYS = {
    "Monday": ("सोमवार", "Somvar"), "Tuesday": ("मंगलवार", "Mangalvar"),
    "Wednesday": ("बुधवार", "Budhvar"), "Thursday": ("गुरुवार", "Guruvar"),
    "Friday": ("शुक्रवार", "Shukravar"), "Saturday": ("शनिवार", "Shanivar"),
    "Sunday": ("रविवार", "Ravivar"),
}  # fmt: skip
MONTHS = {
    "January": "जनवरी", "February": "फ़रवरी", "March": "मार्च", "April": "अप्रैल", "May": "मई",
    "June": "जून", "July": "जुलाई", "August": "अगस्त", "September": "सितंबर",
    "October": "अक्टूबर", "November": "नवंबर", "December": "दिसंबर",
}  # fmt: skip
_DATE = re.compile(r"(?P<w>Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), "
                   r"(?P<d>\d{1,2}) (?P<m>[A-Z][a-z]+)")  # fmt: skip


def _date(match: re.Match[str], lang: str) -> str:
    hi, hl = WEEKDAYS[match["w"]]
    if lang == "hi":
        return f"{hi}, {match['d']} {MONTHS.get(match['m'], match['m'])}"
    return f"{hl}, {match['d']} {match['m']}"


def _fragment(value: str, lang: str) -> str:
    """Translate the day/time phrases replies embed: today, tomorrow, on <date>, after <time>."""
    v = value
    if m := re.fullmatch(r"from (.+) to (.+)", v):
        a, b = _fragment(m[1], lang), _fragment(m[2], lang)
        return f"{a} से {b} तक" if lang == "hi" else f"{a} se {b} tak"
    if m := re.fullmatch(r"(.*?) ?after (\d{1,2}(?::\d{2})? [AP]M)", v):
        head = _fragment(m[1], lang) if m[1] else ""
        tail = f"{m[2]} के बाद" if lang == "hi" else f"{m[2]} ke baad"
        return f"{head} {tail}".strip()
    words = {"today": ("आज", "aaj"), "tomorrow": ("कल", "kal")}
    if v in words:
        return words[v][0 if lang == "hi" else 1]
    if m := re.fullmatch(r"on (.+)", v):
        inner = _DATE.sub(lambda d: _date(d, lang), m[1])
        return f"{inner} को" if lang == "hi" else f"{inner} ko"
    return _DATE.sub(lambda d: _date(d, lang), v)


# Status phrases replies use, by language.
REQUEST_STATUS = {
    "is open and waiting for the department": ("खुली है और विभाग के पास है",
                                               "open hai aur department ke paas hai"),
    "is in progress with the department": ("पर विभाग काम कर रहा है",
                                           "par department kaam kar raha hai"),
    "is closed": ("बंद हो चुकी है", "band ho chuki hai"),
    "was reopened and is with the department again": ("फिर से खोली गई है",
                                                     "phir se kholi gayi hai"),
}  # fmt: skip
LEAVE_STATUS = {
    "is pending approval": ("की मंज़ूरी बाकी है", "ka approval pending hai"),
    "has been approved": ("मंज़ूर हो गई है", "approve ho gayi hai"),
    "was not approved": ("मंज़ूर नहीं हुई", "approve nahi hui"),
    "was cancelled": ("रद्द हो गई", "cancel ho gayi"),
}  # fmt: skip
WHICH = {"lowest": ("कम", "kam"), "highest": ("ज़्यादा", "zyada")}
MANDATORY = {", mandatory": (", अनिवार्य", ", mandatory"), "": ("", "")}


def _pick(table: dict[str, tuple[str, str]]) -> Callable[[str, str], str]:
    return lambda value, lang: table[value][0 if lang == "hi" else 1]


# (English sentence pattern, templates, per-group converters). Days and dates are translated in
# the groups named d and a; groups listed in the converters map use a status table instead.
_DAY = r"(?P<d>today|tomorrow|on .+?)"
RULES: list[tuple[str, Templates, dict[str, Callable[[str, str], str]]]] = [
    # attendance
    (r"You're below (?P<t>\d+) percent in (?P<n>\d+) of your (?P<m>\d+) courses with classes so far\.",
     {"hi": "आपके {m} में से {n} कोर्स में अटेंडेंस {t} प्रतिशत से कम है।",
      "hinglish": "Aapke {m} mein se {n} course mein attendance {t} percent se kam hai."}, {}),
    (r"You're at or above (?P<t>\d+) percent in all (?P<m>\d+) of your courses with classes so far\.",
     {"hi": "आपके सभी {m} कोर्स में अटेंडेंस {t} प्रतिशत या उससे ज़्यादा है।",
      "hinglish": "Aapke saare {m} courses mein attendance {t} percent ya usse zyada hai."}, {}),
    (r"The closest is (?P<c>.+) at (?P<p>\d+) percent\.",
     {"hi": "सबसे कम {c} में है, {p} प्रतिशत।", "hinglish": "Sabse kam {c} mein hai, {p} percent."}, {}),
    (r"(?P<c>.+) is at (?P<p>\d+) percent; attend the next (?P<k>\d+) class(?:es)? to reach (?P<t>\d+)\.",
     {"hi": "{c} में {p} प्रतिशत है; {t} तक पहुँचने के लिए अगली {k} क्लास अटेंड करें।",
      "hinglish": "{c} mein {p} percent hai; {t} tak pahunchne ke liye agli {k} classes attend karein."}, {}),
    (r"In (?P<c>.+), you've attended (?P<a2>\d+) of (?P<h>\d+) classes\.",
     {"hi": "{c} में आपने {h} में से {a2} क्लास अटेंड की हैं।",
      "hinglish": "{c} mein aapne {h} mein se {a2} classes attend ki hain."}, {}),
    (r"You've attended (?P<a2>\d+) of (?P<h>\d+) classes\.",
     {"hi": "आपने {h} में से {a2} क्लास अटेंड की हैं।",
      "hinglish": "Aapne {h} mein se {a2} classes attend ki hain."}, {}),
    (r"That's (?P<p>\d+) percent\.", {"hi": "यानी {p} प्रतिशत।", "hinglish": "Yaani {p} percent."}, {}),
    (r"That's below the (?P<t>\d+) percent minimum\. Attend the next (?P<k>\d+) class(?:es)? in a row to reach it\.",
     {"hi": "यह न्यूनतम {t} प्रतिशत से कम है। वहाँ पहुँचने के लिए लगातार अगली {k} क्लास अटेंड करें।",
      "hinglish": "Yeh minimum {t} percent se kam hai. Wahan pahunchne ke liye lagatar agli {k} classes attend karein."}, {}),
    (r"You can miss up to (?P<k>\d+) more class(?:es)? and stay above (?P<t>\d+) percent\.",
     {"hi": "आप {t} प्रतिशत से ऊपर रहते हुए {k} और क्लास छोड़ सकते हैं।",
      "hinglish": "Aap {t} percent se upar rehte hue {k} aur classes chhod sakte hain."}, {}),
    (r"You're just at the (?P<t>\d+) percent minimum, so don't miss the next class\.",
     {"hi": "आप ठीक {t} प्रतिशत पर हैं, इसलिए अगली क्लास न छोड़ें।",
      "hinglish": "Aap bilkul {t} percent par hain, isliye agli class mat chhodiye."}, {}),
    (r"Your (?P<w>lowest|highest) attendance is in (?P<c>.+), at (?P<p>\d+) percent\.",
     {"hi": "आपकी सबसे {w} अटेंडेंस {c} में है, {p} प्रतिशत।",
      "hinglish": "Aapki sabse {w} attendance {c} mein hai, {p} percent."}, {"w": _pick(WHICH)}),
    # fees
    (r"You have (?P<r>[\d,.]+) rupees due in total\.",
     {"hi": "आपकी कुल {r} रुपये फीस बाकी है।", "hinglish": "Aapki kul {r} rupaye fees baaki hai."}, {}),
    (r"(?P<r>[\d,.]+) rupees of that is overdue\.",
     {"hi": "इसमें से {r} रुपये की तारीख निकल चुकी है।", "hinglish": "Ismein se {r} rupaye overdue hain."}, {}),
    (r"The next payment, (?P<x>.+), is due (?P<d>.+)\.",
     {"hi": "अगला भुगतान, {x}, {d} देना है।", "hinglish": "Agla payment, {x}, {d} dena hai."}, {}),
    (r"You have no fees due right now\.",
     {"hi": "अभी आपकी कोई फीस बाकी नहीं है।", "hinglish": "Abhi aapki koi fees baaki nahi hai."}, {}),
    (r"Your fee status is NIL\.",
     {"hi": "आपका फीस स्टेटस NIL है।", "hinglish": "Aapka fee status NIL hai."}, {}),
    (r"Your (?P<x>.+) of (?P<r>[\d,.]+) rupees is fully paid\.",
     {"hi": "आपकी {x} के {r} रुपये पूरे जमा हैं।", "hinglish": "Aapki {x} ke {r} rupaye poore jama hain."}, {}),
    (r"Your (?P<x>.+) has (?P<r>[\d,.]+) rupees pending, overdue since (?P<d>.+)\.",
     {"hi": "आपकी {x} के {r} रुपये बाकी हैं, {d} से तारीख निकल चुकी है।",
      "hinglish": "Aapki {x} ke {r} rupaye baaki hain, {d} se overdue hain."}, {}),
    (r"Your (?P<x>.+) has (?P<r>[\d,.]+) rupees pending, due (?P<d>.+)\.",
     {"hi": "आपकी {x} के {r} रुपये बाकी हैं, {d} तक देने हैं।",
      "hinglish": "Aapki {x} ke {r} rupaye baaki hain, {d} tak dene hain."}, {}),
    # timetable
    (rf"You have (?P<n>\d+) class(?:es)? {_DAY}(?P<a> after .+)?\.",
     {"hi": "{d}{a} आपकी {n} क्लास हैं।", "hinglish": "{d}{a} aapki {n} classes hain."}, {}),
    (rf"You have no classes {_DAY}(?P<a> after .+)?\.",
     {"hi": "{d}{a} आपकी कोई क्लास नहीं है।", "hinglish": "{d}{a} aapki koi class nahi hai."}, {}),
    (r"You have no more classes (?P<d>.+)\.",
     {"hi": "{d} आपकी और कोई क्लास नहीं है।", "hinglish": "{d} aapki aur koi class nahi hai."}, {}),
    (r"Your next class is (?P<c>.+), at (?P<t>\d{1,2}(?::\d{2})? [AP]M) in room (?P<o>\S+?)(?P<m>, mandatory)?\.",
     {"hi": "आपकी अगली क्लास {t} बजे {c} है, कमरा {o}{m}।",
      "hinglish": "Aapki agli class {t} baje {c} hai, room {o}{m}."}, {"m": _pick(MANDATORY)}),
    (r"(?P<c>[A-Z]+ \d+, .+?), at (?P<t>\d{1,2}(?::\d{2})? [AP]M) in room (?P<o>\S+?)(?P<m>, mandatory)?\.",
     {"hi": "{t} बजे {c}, कमरा {o}{m}।", "hinglish": "{t} baje {c}, room {o}{m}."},
     {"m": _pick(MANDATORY)}),
    (r"And (?P<n>\d+) more on screen\.",
     {"hi": "बाकी {n} स्क्रीन पर हैं।", "hinglish": "Baaki {n} screen par hain."}, {}),
    # exams
    (rf"Your next exam is (?P<c>.+), (?P<k>End-term|Mid-term|Practical), {_DAY} at (?P<t>.+)\.",
     {"hi": "आपकी अगली परीक्षा {c} की है, {k}, {d} {t} बजे।",
      "hinglish": "Aapka agla exam {c} ka hai, {k}, {d} {t} baje."}, {}),
    (r"Your seat is (?P<s>\S+) in room (?P<o>\S+), (?P<b>.+)\.",
     {"hi": "आपकी सीट {s} है, कमरा {o}, {b}।", "hinglish": "Aapki seat {s} hai, room {o}, {b}."}, {}),
    (r"Your seat hasn't been allotted yet\.",
     {"hi": "आपकी सीट अभी तय नहीं हुई है।", "hinglish": "Aapki seat abhi allot nahi hui hai."}, {}),
    (r"You have (?P<n>\d+) more exams? after that, on screen\.",
     {"hi": "इसके बाद {n} और परीक्षाएँ हैं, स्क्रीन पर देखें।",
      "hinglish": "Iske baad {n} aur exams hain, screen par dekhein."}, {}),
    (r"You have no upcoming exams\.",
     {"hi": "आपकी कोई आने वाली परीक्षा नहीं है।", "hinglish": "Aapka koi upcoming exam nahi hai."}, {}),
    # assignments
    (r"You have (?P<n>\d+) pending assignments?\.",
     {"hi": "आपके {n} असाइनमेंट बाकी हैं।", "hinglish": "Aapke {n} assignments pending hain."}, {}),
    (r"The next one is (?P<x>.+) for (?P<c>.+), due (?P<d>.+)\.",
     {"hi": "अगला {c} का {x} है, {d} तक जमा करना है।",
      "hinglish": "Agla {c} ka {x} hai, {d} tak submit karna hai."}, {}),
    (r"You have no pending assignments\.",
     {"hi": "आपका कोई असाइनमेंट बाकी नहीं है।", "hinglish": "Aapka koi assignment pending nahi hai."}, {}),
    # navigate
    (r"Opening (?P<x>.+)\.", {"hi": "{x} खोल रहा हूँ।", "hinglish": "{x} khol raha hoon."}, {}),
    (r"You're already on (?P<x>.+)\.",
     {"hi": "आप पहले से {x} पर हैं।", "hinglish": "Aap pehle se {x} par hain."}, {}),
    # track
    (r"Your latest request, number (?P<n>[\d ]+), (?P<x>.+), (?P<s>is open and waiting for the department|is in progress with the department|is closed|was reopened and is with the department again)\.",
     {"hi": "आपकी आखिरी रिक्वेस्ट, नंबर {n}, {x}, {s}।",
      "hinglish": "Aapki aakhri request, number {n}, {x}, {s}."}, {"s": _pick(REQUEST_STATUS)}),
    (r"Request, number (?P<n>[\d ]+), (?P<x>.+), (?P<s>is open and waiting for the department|is in progress with the department|is closed|was reopened and is with the department again)\.",
     {"hi": "रिक्वेस्ट नंबर {n}, {x}, {s}।", "hinglish": "Request number {n}, {x}, {s}."},
     {"s": _pick(REQUEST_STATUS)}),
    (r"Your latest hostel leave, (?P<d>.+), (?P<s>is pending approval|has been approved|was not approved|was cancelled)\.",
     {"hi": "आपकी आखिरी हॉस्टल लीव, {d}, {s}।",
      "hinglish": "Aapki aakhri hostel leave, {d}, {s}."}, {"s": _pick(LEAVE_STATUS)}),
    # do: read-back, confirmation, results
    (r"I'll log an? (?P<k>.+?) request, (?P<x>.+?), for (?P<b>.+?) room (?P<o>\S+): (?P<c>.+)\.",
     {"hi": "मैं {k} की रिक्वेस्ट दर्ज करूँगा, {x}, {b} कमरा {o} के लिए: {c}।",
      "hinglish": "Main {k} ki request daalunga, {x}, {b} room {o} ke liye: {c}."}, {}),
    (r"I'll log an? (?P<k>.+?) request, (?P<x>.+?),: (?P<c>.+)\.",
     {"hi": "मैं {k} की रिक्वेस्ट दर्ज करूँगा, {x}: {c}।",
      "hinglish": "Main {k} ki request daalunga, {x}: {c}."}, {}),
    (r"By confirming, you accept the RMS declarations\.",
     {"hi": "पुष्टि करने पर आप RMS की घोषणाएँ स्वीकार करते हैं।",
      "hinglish": "Confirm karne par aap RMS ki declarations accept karte hain."}, {}),
    (r"Shall I go ahead\? Say yes to go ahead, or no to cancel\.",
     {"hi": "क्या मैं आगे बढ़ूँ? हाँ कहें तो आगे बढ़ूँगा, ना कहें तो रद्द।",
      "hinglish": "Kya main aage badhoon? Haan bolein to aage badhunga, nahi bolein to cancel."}, {}),
    (r"Say yes to go ahead, or no to cancel\.",
     {"hi": "हाँ कहें तो आगे बढ़ूँगा, ना कहें तो रद्द।",
      "hinglish": "Haan bolein to aage badhunga, nahi bolein to cancel."}, {}),
    (r"I haven't done anything yet\.",
     {"hi": "मैंने अभी कुछ नहीं किया है।", "hinglish": "Maine abhi kuch nahi kiya hai."}, {}),
    (r"Done\. Your request number is (?P<n>[\d ]+)\.",
     {"hi": "हो गया। आपका रिक्वेस्ट नंबर है {n}।", "hinglish": "Ho gaya. Aapka request number hai {n}."}, {}),
    (r"The full request ID is (?P<i>\S+)\. You can follow it in RMS History\.",
     {"hi": "पूरा रिक्वेस्ट ID {i} है। आप इसे RMS History में देख सकते हैं।",
      "hinglish": "Poora request ID {i} hai. Aap ise RMS History mein dekh sakte hain."}, {}),
    (r"I'll apply for hostel leave (?P<d>.+), reason: (?P<x>.+)\.",
     {"hi": "मैं {d} की हॉस्टल लीव अप्लाई करूँगा, कारण: {x}।",
      "hinglish": "Main {d} ki hostel leave apply karunga, reason: {x}."}, {}),
    (r"Done\. Your hostel leave for (?P<n>\d+) days?, starting (?P<d>.+), is applied and pending approval\.",
     {"hi": "हो गया। {d} से {n} दिन की हॉस्टल लीव अप्लाई हो गई है, मंज़ूरी बाकी है।",
      "hinglish": "Ho gaya. {d} se {n} din ki hostel leave apply ho gayi hai, approval pending hai."}, {}),
    (r"Okay, I haven't (?:logged the request|applied for leave)\.",
     {"hi": "ठीक है, मैंने कुछ दर्ज नहीं किया।", "hinglish": "Theek hai, maine kuch submit nahi kiya."}, {}),
    (r"You already have an open request like this: number (?P<n>[\d ]+), (?P<x>.+)\.",
     {"hi": "ऐसी एक रिक्वेस्ट पहले से खुली है: नंबर {n}, {x}।",
      "hinglish": "Aisi ek request pehle se open hai: number {n}, {x}."}, {}),
    (r"Shall I add what you said to it as a note\? Say yes to go ahead, or no to cancel\.",
     {"hi": "क्या आपकी बात उसी रिक्वेस्ट में नोट के रूप में जोड़ दूँ? हाँ या ना कहें।",
      "hinglish": "Kya aapki baat usi request mein note ke roop mein jod doon? Haan ya nahi bolein."}, {}),
    (r"Done\. I've added your note to request number (?P<n>[\d ]+)\.",
     {"hi": "हो गया। आपका नोट रिक्वेस्ट नंबर {n} में जोड़ दिया गया है।",
      "hinglish": "Ho gaya. Aapka note request number {n} mein jod diya gaya hai."}, {}),
    (r"I couldn't confirm the note was added\.",
     {"hi": "मैं पक्का नहीं कर पाया कि नोट जुड़ा या नहीं।",
      "hinglish": "Main confirm nahi kar paaya ki note juda ya nahi."}, {}),
    (r"Please check the request in RMS History before trying again\.",
     {"hi": "दोबारा कोशिश करने से पहले RMS History में रिक्वेस्ट देख लें।",
      "hinglish": "Dobara try karne se pehle RMS History mein request dekh lein."}, {}),
    (r"Which block and room is it\? For example, BH 3, room 412\.",
     {"hi": "कौन सा ब्लॉक और कमरा? जैसे BH 3, कमरा 412।",
      "hinglish": "Kaunsa block aur room? Jaise BH 3, room 412."}, {}),
    (r"Which dates\? For example, from Friday to Sunday, or just tomorrow\.",
     {"hi": "किन तारीखों के लिए? जैसे शुक्रवार से रविवार, या सिर्फ़ कल।",
      "hinglish": "Kin dates ke liye? Jaise Friday se Sunday, ya sirf kal."}, {}),
    (r"What's the reason for your leave\?",
     {"hi": "छुट्टी का कारण क्या है?", "hinglish": "Leave ka reason kya hai?"}, {}),
    # learn: the rule itself is quoted in the document's own words; only the framing changes
    (r"According to the (?P<x>.+?), section (?P<n>\d+): (?P<q>.+)",
     {"hi": "नियमावली ({x}, सेक्शन {n}) के अनुसार: {q}",
      "hinglish": "Rulebook ({x}, section {n}) ke hisaab se: {q}"}, {}),
    (r"Source: (?P<x>.+), issued (?P<i>\d{1,2} [A-Z][a-z]+ \d{4})\.",
     {"hi": "स्रोत: {x}, जारी {i}।", "hinglish": "Source: {x}, issued {i}."},
     {"i": lambda v, lang: " ".join(MONTHS.get(w, w) for w in v.split()) if lang == "hi" else v}),
    (r"I'm not sure about that from the university rules\.",
     {"hi": "मुझे यूनिवर्सिटी के नियमों में इसका पक्का जवाब नहीं मिला।",
      "hinglish": "Mujhe university ke rules mein iska pakka jawab nahi mila."}, {}),
    (r"Shall I log an RMS request with your question, so the right office can answer\? Say yes to go ahead, or no to cancel\.",
     {"hi": "क्या मैं आपका सवाल RMS रिक्वेस्ट के रूप में दर्ज करूँ, ताकि सही ऑफ़िस जवाब दे सके? हाँ या ना कहें।",
      "hinglish": "Kya main aapka sawaal RMS request ke roop mein daal doon, taaki sahi office jawab de sake? Haan ya nahi bolein."}, {}),
    # hand-off to staff
    (r"If you are in danger, call campus security or 112 right now\.",
     {"hi": "अगर आप खतरे में हैं, तो अभी कैंपस सिक्योरिटी या 112 पर कॉल करें।",
      "hinglish": "Agar aap khatre mein hain, toh abhi campus security ya 112 par call karein."}, {}),
    (r"I've alerted staff as urgent, and someone will contact you\.",
     {"hi": "मैंने स्टाफ़ को तुरंत सूचना दे दी है, कोई आपसे संपर्क करेगा।",
      "hinglish": "Maine staff ko urgent alert bhej diya hai, koi aapse contact karega."}, {}),
    (r"I've passed this to a staff member, who will follow up with you\.",
     {"hi": "मैंने यह बात स्टाफ़ तक पहुँचा दी है, वे आपसे संपर्क करेंगे।",
      "hinglish": "Maine yeh baat staff tak pahuncha di hai, woh aapse contact karenge."}, {}),
    (r"I'm sorry this has been frustrating\.",
     {"hi": "मुझे खेद है कि आपको परेशानी हुई।", "hinglish": "Sorry, aapko pareshani hui."}, {}),
    # general
    (r"Hi (?P<x>[\w ]+)!", {"hi": "नमस्ते {x}!", "hinglish": "Namaste {x}!"}, {}),
    (r"Ask me about your attendance, fees, timetable, exams or assignments\.",
     {"hi": "मुझसे अपनी अटेंडेंस, फीस, टाइमटेबल, परीक्षा या असाइनमेंट के बारे में पूछें।",
      "hinglish": "Mujhse apni attendance, fees, timetable, exams ya assignments ke baare mein poochiye."}, {}),
    (r"Sorry, I can only help with your student portal\.",
     {"hi": "माफ़ कीजिए, मैं सिर्फ़ आपके स्टूडेंट पोर्टल में मदद कर सकता हूँ।",
      "hinglish": "Sorry, main sirf aapke student portal mein madad kar sakta hoon."}, {}),
    (r"Try asking about your attendance, fees or timetable\.",
     {"hi": "अपनी अटेंडेंस, फीस या टाइमटेबल के बारे में पूछकर देखें।",
      "hinglish": "Apni attendance, fees ya timetable ke baare mein poochkar dekhiye."}, {}),
]  # fmt: skip

_COMPILED = [(re.compile(rf"^{p}$"), t, c) for p, t, c in RULES]
REPLY_LANGUAGES = ("hi", "hinglish")

# Said when the student asks for a language ("Hindi mein bolo"), in that language.
SWITCHED = {
    "en": "Okay, I'll reply in English from now on.",
    "hi": "ठीक है, अब मैं हिंदी में जवाब दूँगा।",
    "hinglish": "Theek hai, ab main Hinglish mein jawab dunga.",
    "pa": "Okay, Punjabi replies are coming soon; for now I'll reply in English.",
}


def localize(sentence: str, lang: str) -> str:
    """The sentence in `lang` if a template matches, else the English sentence unchanged."""
    if lang not in REPLY_LANGUAGES:
        return sentence
    for pattern, templates, converters in _COMPILED:
        match = pattern.match(sentence)
        if not match:
            continue
        values = {}
        for name, value in match.groupdict(default="").items():
            if name in converters:
                values[name] = converters[name](value, lang)
            elif name in ("d", "a"):
                values[name] = (" " if name == "a" and value else "") + _fragment(
                    value.strip(), lang
                )
            else:
                values[name] = value
        out = templates[lang].format(**values).replace("  ", " ").strip()
        for many, one in _SINGULAR:
            out = re.sub(many, one, out)
        return out[:1].upper() + out[1:]
    return sentence


# Templates are written for plurals; a count of exactly 1 takes the singular.
_SINGULAR = [
    (r"(?<!\d)1 क्लास हैं", "1 क्लास है"),
    (r"(?<!\d)1 classes hain", "1 class hai"),
    (r"(?<!\d)1 असाइनमेंट बाकी हैं", "1 असाइनमेंट बाकी है"),
    (r"(?<!\d)1 assignments pending hain", "1 assignment pending hai"),
    (r"(?<!\d)1 और परीक्षाएँ हैं", "1 और परीक्षा है"),
    (r"(?<!\d)1 aur exams hain", "1 aur exam hai"),
]
