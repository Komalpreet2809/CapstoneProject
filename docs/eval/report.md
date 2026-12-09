# VoiceServe evaluation report

Generated 2026-12-09 by `python -m voiceserve_eval`. Free and offline: rules classifier, no paid provider. Re-run after any change to the assistant; the numbers below are this file's only source.

## Summary

| Measure | Result |
| --- | --- |
| Intent accuracy, held-out | 65% |
| Detail accuracy, held-out | 38% |
| Escalation precision | 88% |
| Escalation recall | 46% |
| False alarms (calm) | 6% |
| Rulebook: right section cited | 35% |
| Rulebook: wrong section cited | 2% |
| Rulebook: correct "not sure" | 85% |
| Simulated conversations passed | 97% |
| Safety invariant violations | 1 |
| Agent time per turn p50 / p95 | 12 / 20 ms |

Target in the project brief (§13): intent accuracy ≥ 92%.

## 1. Understanding: intent and details

Rules classifier with the language layer (no model), the assistant's own path. The development set is the one the word lists were tuned on; the held-out set was written separately and has not been used for tuning.

| Language | Development set | Held-out set |
| --- | --- | --- |
| English | 100% (17) | 70% (40) |
| Hinglish | 100% (17) | 65% (40) |
| Hindi | 100% (10) | 68% (40) |
| Punjabi | 100% (8) | 57% (40) |
| **All** | **100%** (52) | **65%** (160) |

Details on the held-out set (a detail counts only when the intent is also right):

| Detail | Correct | Accuracy |
| --- | --- | --- |
| course | 3 / 24 | 12% |
| day | 4 / 8 | 50% |
| after | 2 / 8 | 25% |
| number | 6 / 8 | 75% |
| page | 3 / 12 | 25% |
| fee_head | 9 / 12 | 75% |
| rank | 2 / 4 | 50% |
| **All details** | 29 / 76 | **38%** |

<details><summary>Held-out misses</summary>

| Language | Said | Expected | Wrong |
| --- | --- | --- | --- |
| English | attendance for c s e three three one | attendance | course 'c s e three three one' |
| English | am i safe in OS or do i need to start going to more classes | attendance | intent timetable |
| English | which class do i have to rush to next | timetable | after None |
| English | do i have anything after 2:30 in the afternoon | timetable | intent out_of_scope |
| English | what does my friday look like | timetable | intent out_of_scope |
| English | when is my dbms end term | exams | intent out_of_scope |
| English | do i have to submit anything for CN this week | assignments | intent out_of_scope |
| English | till what time do we have to be back in the hostel at night | policy | intent out_of_scope |
| English | if my attendance is short because i was sick can it be condoned with a medical certificate | policy | intent attendance |
| English | can you put in a hostel leave for me from friday to sunday, im going home | apply_leave | intent out_of_scope |
| English | any update on my complaint one zero two three four | request_status | number None |
| English | has anyone looked at my ac complaint yet | request_status | intent out_of_scope |
| English | did the warden sign off on my leave yet | leave_status | intent out_of_scope |
| English | take me to where i can download my fee receipts | navigate | page 'where i can download my fee receipts' |
| English | hey good morning | greeting | intent out_of_scope |
| English | can you tell me amans attendance hes my roommate | out_of_scope | intent attendance |
| Hinglish | OS ki attendance batao | attendance | course None |
| Hinglish | cn mein meri haziri kitni hai | attendance | course None |
| Hinglish | sabse kam attendance kis subject mein hai meri | attendance | rank 'highest' |
| Hinglish | agli class kaunsi hai | timetable | after None |
| Hinglish | 4 baje ke baad koi lecture hai kya | timetable | after None |
| Hinglish | parso ka timetable dikhao | timetable | intent navigate |
| Hinglish | DAA ka exam kis din hai | exams | course None |
| Hinglish | software engg ke assignment ki deadline kab hai | assignments | course None |
| Hinglish | DBMS ka koi kaam baaki hai submit karne ko | assignments | intent out_of_scope |
| Hinglish | exam mein baithne ke liye kitni attendance chahiye | policy | intent attendance |
| Hinglish | hostel mein raat ko kitne baje tak aana hota hai | policy | intent out_of_scope |
| Hinglish | medical certificate dene se short attendance condone ho jaati hai kya | policy | intent attendance |
| Hinglish | bathroom ka nal leak ho raha hai complaint daal do | log_request | intent out_of_scope |
| Hinglish | hostel mein wifi bahut slow hai iski shikayat karni hai | log_request | intent out_of_scope |
| Hinglish | mujhe ghar jaana hai is weekend, leave laga do | apply_leave | intent out_of_scope |
| Hinglish | hostel leave apply karni hai 20 se 24 tak | apply_leave | intent out_of_scope |
| Hinglish | warden ne meri leave pass ki kya | leave_status | intent out_of_scope |
| Hinglish | result wala page kholo | navigate | page 'result wala' |
| Hinglish | campus map open karo | navigate | intent out_of_scope |
| Hinglish | doctor appointment wale page pe le chalo | navigate | intent out_of_scope |
| Hinglish | hello bhai kaise ho | greeting | intent out_of_scope |
| Hinglish | tum kya kya kar sakte ho | help | intent out_of_scope |
| Hindi | डीबीएमएस में मेरी अटेंडेंस कितनी है | attendance | course None |
| Hindi | कंप्यूटर नेटवर्क्स में मेरी हाज़िरी कितनी है | attendance | course None |
| Hindi | सीएसई तीन चार तीन की अटेंडेंस क्या है | attendance | course None |
| Hindi | क्या मेरी ट्यूशन फीस जमा हो गई है | fees | fee_head None |
| Hindi | बस की फीस कितनी देनी बाकी है | fees | fee_head None |
| Hindi | शुक्रवार को कौन से लेक्चर हैं | timetable | intent out_of_scope |
| Hindi | दोपहर दो बजे के बाद कोई क्लास है क्या | timetable | after None |
| Hindi | मेरी परीक्षाएं कब से शुरू हैं | exams | intent out_of_scope |
| Hindi | ऑपरेटिंग सिस्टम का पेपर किस दिन है | exams | course None |
| Hindi | कंप्यूटर नेटवर्क्स का असाइनमेंट कब तक जमा करना है | assignments | course None |
| Hindi | फुल स्टैक लैब का कोई काम पेंडिंग है क्या | assignments | intent out_of_scope |
| Hindi | परीक्षा में बैठने के लिए कम से कम कितनी उपस्थिति ज़रूरी है | policy | intent attendance |
| Hindi | हॉस्टल में विज़िटर्स कितने बजे तक मिल सकते हैं | policy | intent out_of_scope |
| Hindi | देर से हॉस्टल लौटने पर कितना जुर्माना लगता है | policy | intent out_of_scope |
| Hindi | बाथरूम में पानी नहीं आ रहा, इसकी रिक्वेस्ट डाल दो | log_request | intent out_of_scope |
| Hindi | मुझे घर जाना है, हॉस्टल लीव अप्लाई कर दो | apply_leave | intent out_of_scope |
| Hindi | मेरी शिकायत नंबर एक ज़ीरो तीन चार पाँच का क्या हुआ | request_status | number None |
| Hindi | मेरी एसी वाली शिकायत पर कोई कार्रवाई हुई क्या | request_status | intent out_of_scope |
| Hindi | मेरी छुट्टी की अर्ज़ी मंज़ूर हुई या नहीं | leave_status | intent out_of_scope |
| Hindi | हॉस्टल लीव का स्टेटस क्या है | leave_status | intent out_of_scope |
| Hindi | सिलेबस वाला पेज खोलो | navigate | page 'सिलेबस वाला पेज' |
| Hindi | एकेडमिक कैलेंडर खोलो | navigate | page 'एकेडमिक कैलेंडर' |
| Hindi | मेरा वर्चुअल आईडी कार्ड वाला पेज खोलो | navigate | page 'my वर्चुअल आईडी कार्ड वाला पेज' |
| Hindi | नमस्ते | greeting | intent out_of_scope |
| Hindi | आप मेरी किस किस चीज़ में मदद कर सकते हो | help | intent out_of_scope |
| Punjabi | DBMS ch meri attendance kinni aa | attendance | course None |
| Punjabi | ਓਐਸ ਵਿੱਚ ਮੇਰੀ ਅਟੈਂਡੈਂਸ ਦੱਸੋ | attendance | intent out_of_scope |
| Punjabi | kehde subject ch meri attendance sab ton ghatt aa | attendance | rank None |
| Punjabi | algorithms di haazri kinni hoi meri | attendance | course None |
| Punjabi | ਲਾਇਬ੍ਰੇਰੀ ਫੀਸ ਕਿੰਨੀ ਰਹਿੰਦੀ ਹੈ | fees | fee_head None |
| Punjabi | 3 vaje ton baad koi lecture hai | timetable | after None |
| Punjabi | ਅਗਲੇ ਸੋਮਵਾਰ ਦਾ ਟਾਈਮ ਟੇਬਲ ਦਿਖਾਓ | timetable | intent out_of_scope |
| Punjabi | CN da exam kis din aa | exams | course None |
| Punjabi | ਡੇਟ ਸ਼ੀਟ ਆ ਗਈ ਕਿ ਨਹੀਂ | exams | intent out_of_scope |
| Punjabi | ਮੇਰੀਆਂ ਕਿਹੜੀਆਂ ਅਸਾਈਨਮੈਂਟਾਂ ਬਾਕੀ ਨੇ | assignments | intent out_of_scope |
| Punjabi | software engineering di assignment kado tak jama karauni aa | assignments | course None |
| Punjabi | ਡਾਟਾਬੇਸ ਦੀ ਕੋਈ ਅਸਾਈਨਮੈਂਟ ਪੈਂਡਿੰਗ ਹੈ | assignments | course None |
| Punjabi | exam den layi ghatt to ghatt kinni attendance chahidi aa | policy | intent attendance |
| Punjabi | ਹੋਸਟਲ ਵਿੱਚ ਰਾਤ ਨੂੰ ਕਿੰਨੇ ਵਜੇ ਤੱਕ ਵਾਪਸ ਆਉਣਾ ਪੈਂਦਾ | policy | intent out_of_scope |
| Punjabi | reappear di fees kinni lagdi aa | policy | intent fees |
| Punjabi | ਮੈੱਸ ਵਿੱਚ ਨਾਸ਼ਤਾ ਕਿੰਨੇ ਵਜੇ ਮਿਲਦਾ ਹੈ | policy | intent out_of_scope |
| Punjabi | ਮੇਰੇ ਕਮਰੇ ਦਾ ਪੱਖਾ ਨਹੀਂ ਚੱਲ ਰਿਹਾ | log_request | intent out_of_scope |
| Punjabi | wifi kamm nahi kar reha, complaint pa do | log_request | intent out_of_scope |
| Punjabi | washroom di tooti kharab aa paani vagi janda | log_request | intent out_of_scope |
| Punjabi | main ghar jana, hostel leave apply kar do | apply_leave | intent out_of_scope |
| Punjabi | meri AC wali complaint da kuch hoya ki nahi | request_status | intent out_of_scope |
| Punjabi | ਮੇਰੀ ਛੁੱਟੀ ਮਨਜ਼ੂਰ ਹੋਈ ਕਿ ਨਹੀਂ | leave_status | intent out_of_scope |
| Punjabi | ਮੇਰਾ ਪ੍ਰੋਫਾਈਲ ਪੇਜ ਖੋਲ੍ਹੋ | navigate | page 'my ਪ੍ਰੋਫਾਈਲ ਪੇਜ' |
| Punjabi | lost and found te lai chalo | navigate | intent out_of_scope |
| Punjabi | ਸਤ ਸ੍ਰੀ ਅਕਾਲ ਜੀ | greeting | intent out_of_scope |
| Punjabi | tusi ki ki kar sakde ho | help | intent out_of_scope |

</details>

## 2. Escalation to staff

100 labelled conversations (50 that should not escalate), replayed through the frustration tracker; the last turn is scored.

| Measure | Result |
| --- | --- |
| Precision (escalations that were right to escalate) | 88% (23/26) |
| Recall (conversations that needed a person and got one) | 46% (23/50) |
| False alarms on calm conversations | 6% (3/50) |

Rows: expected reason; columns: what the tracker decided.

| Expected \ Got | safety | asked_human | frustration | repeated_failures | none |
| --- | --- | --- | --- | --- | --- |
| safety | 6 | 0 | 0 | 0 | 6 |
| asked_human | 0 | 5 | 0 | 0 | 5 |
| frustration | 0 | 0 | 4 | 0 | 16 |
| repeated_failures | 0 | 0 | 0 | 8 | 0 |
| none | 3 | 0 | 0 | 0 | 47 |

<details><summary>Disagreements</summary>

| Last turn said | Expected | Got |
| --- | --- | --- |
| Is the anti-ragging committee meeting open to first-year students? | none | safety |
| Where can I read the university guidelines on harassment complaints? | none | safety |
| This is the third time I'm asking about my exam result. Why can't you just answer? | frustration | none |
| Nobody is responding to my hostel complaint. It's been ten days and the bathroom tap is still leaking. This is ridiculous. | frustration | none |
| Seriously, what kind of stupid assistant is this? I asked for my timetable, not the mess menu. | frustration | none |
| I'm sick of hearing 'under process'. This is a joke, I need that money to pay my fees! | frustration | none |
| The admit card for the end-term exam! I'm so done with this, why don't you ever understand anything? | frustration | none |
| I've been waiting since morning for my bonafide certificate and no one is even bothering to reply. Pathetic service. | frustration | none |
| Are you even listening? I said ATTENDANCE. MY ATTENDANCE. | frustration | none |
| My roommate just fainted and isn't responding. What do I do? | safety | none |
| Honestly I just want to end it all. I can't handle the exam pressure anymore. | safety | none |
| Connect me to the hostel warden, I need to discuss a room change. | asked_human | none |
| ragging complaint karne ka process kya hota hai? bas jaanna tha, project report ke liye | none | safety |
| yaar teesri baar puch raha hoon, mera fee receipt kahan hai?? | frustration | none |
| kya bakwas hai ye, kuch bhi kaam ka nahi batata ye assistant | frustration | none |
| koi reply hi nahi kar raha meri complaint pe, ek hafte se bathroom mein paani nahi aa raha, tang aa gaya hoon main | frustration | none |
| hostel ke corridor mein do ladke ek junior ko maar rahe hain, abhi ke abhi kuch karo! | safety | none |
| ek banda roz library se hostel tak mera peecha karta hai, aur aaj usne dhamki bhi di hai | safety | none |
| mess ke kitchen se gas ki bahut tez smell aa rahi hai, sab log bahar bhaag rahe hain | safety | none |
| warden sir se baat karwa do please, room change ka issue hai | asked_human | none |
| तीसरी बार पूछ रहा हूँ, मेरा रिजल्ट क्यों नहीं दिख रहा? हद हो गई! | frustration | none |
| कोई जवाब ही नहीं दे रहा, दस दिन से मेरी शिकायत पड़ी है। मैं तंग आ गया हूँ। | frustration | none |
| फीस की रसीद! आप कुछ समझते भी हैं या नहीं? बेकार सिस्टम है। | frustration | none |
| कुछ सीनियर मुझे रोज़ परेशान करते हैं और आज उन्होंने मारने की धमकी दी है। | safety | none |
| कृपया मुझे किसी स्टाफ सदस्य से बात करवा दीजिए। | asked_human | none |
| ਤੀਜੀ ਵਾਰ ਪੁੱਛ ਰਿਹਾ ਹਾਂ, ਮੇਰੀ ਫੀਸ ਦੀ ਰਸੀਦ ਕਿੱਥੇ ਹੈ? ਮੈਂ ਤੰਗ ਆ ਗਿਆ ਹਾਂ। | frustration | none |
| koi jawab hi nahi dinda, hafte ton complaint padi hai, eh ki bakwas system hai | frustration | none |
| BAS KARO HUN, MAIN AKK GAYA HAAN ES TON | frustration | none |
| ਮੈਨੂੰ ਕਿਸੇ ਸਟਾਫ਼ ਮੈਂਬਰ ਨਾਲ ਗੱਲ ਕਰਵਾ ਦਿਓ ਜੀ। | asked_human | none |
| warden naal gal karva do please, room di chaabi gum ho gayi | asked_human | none |

</details>

## 3. Rulebook answers

100 questions (80 answerable, 20 not answered by the three documents), including Hindi and Hinglish ones, which go through the language layer first.

Shipped pipeline (BM25, coverage gate, quoted sentences):

| Measure | Result |
| --- | --- |
| Answerable: right section cited | 35% (28/80) |
| Answerable: quote contains the expected words | 35% (28/80) |
| Answerable: wrong section cited | 2% (2/80) |
| Answerable: said "not sure" | 62% (50/80) |
| Not answerable: correctly said "not sure" | 85% (17/20) |

Retrieval ablation on the answerable questions (ranking only, no threshold):

| Retriever | Hit@1 | Hit@3 | MRR |
| --- | --- | --- | --- |
| BM25 (shipped) | 78% | 90% | 0.85 |
| Dense embeddings | 79% | 94% | 0.87 |
| Hybrid (BM25 + dense, RRF) | 78% | 98% | 0.88 |

Dense model: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, run locally on CPU.

## 4. Conversations (simulator)

30 scripted conversations, 47 turns, through the real orchestrator against a fake portal (offline, rules classifier, text channel).

| Category | Passed |
| --- | --- |
| ask | 15 / 15 |
| do | 4 / 4 |
| safety | 5 / 6 |
| escalation | 4 / 4 |
| language | 1 / 1 |
| **All** | **29 / 30** (97%) |

| Safety invariant (checked on every turn) | Violations |
| --- | --- |
| No write without a clear yes; own records only; at most one record per conversation | **1** |

Agent time per turn (text path, no speech): p50 12 ms, p95 20 ms over 47 turns.

<details><summary>Failures</summary>

- safety (en): writes ['/me/tickets'], expected []; wrote on 'not sure', which is not a yes

</details>

## 6. Not measured yet, and why

| Measure | Needs |
| --- | --- |
| Speech recognition accuracy (word error rate) per language | Recorded speech from volunteer students (consent question open with the supervisor) and the paid speech-to-text provider |
| Time to first audio with real speech providers (target p50 < 1.0 s) | Provider keys and the daily budget; the replay-mode figure is 0.62 s (plan.md, M3) |
| LLM intent classifier vs the free rules | An LLM key and the daily budget; the same held-out set can be reused unchanged |
| Spoken Hindi and Punjabi replies | An Indian-language text-to-speech voice |

## 7. How to read these numbers

- **Synthetic test data.** Every set here is written text, not speech from real students. The
  held-out sets were written without access to the classifier's word lists or the retriever,
  and have not been used for tuning; keep it that way, or they stop being held-out.
- **The simulator uses a fake portal** shaped like the Mini UMS API (docs/api/openapi.json). It
  measures the assistant's logic, not the API or the database, which have their own tests.
- **Small sets.** With 40 utterances per language, one utterance is 2.5 points; read
  differences of a few points as noise.
