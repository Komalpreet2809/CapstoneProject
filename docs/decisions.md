# Decision log

One entry per design decision: what was decided, why, and when to revisit. Newest at the
bottom. Status is **Accepted** unless marked **Provisional** (to be confirmed in a later
milestone).

---

### D-001 — The project brief is the spec; the PDF guide is reference only
*M1 · 2026-11-01 · Accepted*

The earlier "Detailed Implementation Guide" PDF differs from the current brief. Where they
conflict, the brief wins. The PDF is still useful for patterns: schema ideas, latency budget,
normaliser tables, evaluation dataset formats.

| Topic | PDF guide | Brief (followed) |
|---|---|---|
| Admissions RAG agent, eligibility engine | CORE | Out of scope |
| Phone channel (Twilio) | CORE | Stretch |
| Gate passes, OASIS placements, mentor booking | CORE tools | Replaced by hostel leave; others out |
| RAG corpus | Public admission brochures | UMS policy documents (attendance, exam, hostel) |
| Front end | Staff dashboard only | Mini UMS web + embedded widget + staff dashboard |
| Mock service | `apps/tools_api` | `apps/mini_ums_api` |
| Auth | Student ID + OTP inside every call | Mini UMS login session; where OTP fits on the web (login step, the agent's "authenticate if needed" node, or both) is an open question for M2 |

The PDF also uses a real university's name; nothing in the code or UI does (brief §6.1).

### D-002 — Repository layout
*M1 · 2026-11-01 · Accepted*

Follows brief §11, with three additions:
- `libs/common` — shared Python code (settings, JSON logging, log masking, health checks).
  Every service needs these, and copying them would drift.
- `infra/docker/` — one Dockerfile per *kind* of service (Python, Next.js) instead of one per
  app, so the three Python services and two Next.js apps can't drift apart.
- `compose.yaml` and `Makefile` at the root (not in `infra/`), so `docker compose` and `make`
  work without flags. GitHub requires workflows in `.github/workflows/`.

### D-003 — Python: uv workspace pinned to 3.11
*M1 · 2026-11-01 · Accepted*

One uv workspace, one `uv.lock`, `src/` layout, Python pinned to 3.11 (`.python-version`,
`requires-python = ">=3.11,<3.12"`). uv downloads 3.11 itself, so the system Python (3.13 on
the dev machine) doesn't matter. Docker images build from the same lockfile with
`uv sync --frozen --package <service>`.

Library packages get a `voiceserve_` prefix (`voiceserve_rag`, `voiceserve_eval`, ...)
because names like `eval` and `language` are too generic to import safely. Service packages
keep their directory names (`mini_ums_api`, `orchestrator`, `gateway`).

### D-004 — JS apps are independent npm projects
*M1 · 2026-11-01 · Accepted*

`mini_ums_web`, `dashboard` and `widget` each have their own `package-lock.json`, with no npm
workspace. They share almost no code (the widget is deliberately framework-free), and
independent projects give simple, self-contained Docker builds. Revisit if shared UI code
appears between the two Next.js apps.

### D-005 — Next.js 16 + Tailwind 4 with framework defaults
*M1 · 2026-11-01 · Accepted*

Versions checked on npm on 2026-11-01: Next 16.4.3, React 19.3, Tailwind 4.3. We keep what
`create-next-app` turns on (Cache Components, partial prefetching, Turbopack Tailwind loader)
rather than fighting the defaults. Consequence: anything read at request time (env vars,
service status) must sit behind `await connection()` inside a `<Suspense>` boundary.
TypeScript stays on 5.x (TS 7 is out but Next 16 ships with 5.x).

### D-006 — Exact image tags
*M1 · 2026-11-01 · Accepted*

No `latest` tags. Pinned: `python:3.11.18-slim-bookworm`, `node:24.22.2-alpine`,
`nginx:1.30.6-alpine`, `pgvector/pgvector:0.8.7-pg16`, `redis:7.4.12-alpine`,
`livekit/livekit-server:v1.13.11`, `ghcr.io/astral-sh/uv:0.13.6`. Bumped deliberately.

### D-007 — Host ports avoid common clashes
*M1 · 2026-11-01 · Accepted*

Postgres is exposed on **5433** and Redis on **6380**, because 5432/6379 are often taken by
other local stacks (they were on the dev machine). The widget uses **4100** (4000 was taken).
Every host port can be overridden in `.env`. Inside the Compose network, services use the
standard ports.

### D-008 — One Postgres (with pgvector) for UMS data and rulebook embeddings
*M1 · 2026-11-01 · Accepted*

Matches the brief's stack. One database to run, back up and seed. The `vector` extension is
created on first start (`infra/postgres/init/`), and `mini_ums_api` won't report ready until
it exists.

### D-009 — LiveKit: self-hosted dev server locally
*M1 · 2026-11-01 · Provisional — confirm in M3*

Compose runs `livekit-server --dev` (placeholder keys `devkey`/`secret`; TCP 7881, UDP 7882),
so the stack runs offline with no account. Risk: WebRTC UDP through Docker Desktop on Windows
can be unreliable. M3 tests real audio; if it fails, we switch `LIVEKIT_URL` to LiveKit Cloud
without code changes.

### D-010 — Langfuse is not in Compose yet
*M1 · 2026-11-01 · Provisional — decide in M3*

Self-hosted Langfuse v3 needs ClickHouse, MinIO, Redis and Postgres (four or more extra
containers). Tracing starts in M3, so the choice (Langfuse Cloud, self-host behind a Compose
profile, or OpenTelemetry) is made there. `.env.example` already has the keys.

### D-011 — The widget is served from its own origin
*M1 · 2026-11-01 · Accepted*

The widget is a framework-free TypeScript bundle (esbuild, IIFE, ~3 KB) served by nginx on
its own port, with CORS. The Mini UMS loads it as a third-party script, the way a real UMS
would. It renders inside a Shadow DOM so host-page CSS and widget CSS can't affect each other.
The script URL is read at request time (`WIDGET_URL`), so one image works in any environment.

### D-012 — `/health` vs `/ready`, and `make up` waits for both
*M1 · 2026-11-01 · Accepted*

Every Python service exposes `/health` (process alive, no I/O) and `/ready` (checks its real
dependencies concurrently with a 2 s timeout; 503 if any fail). Compose healthchecks poll
`/ready`, and `depends_on: service_healthy` orders startup. `make up` runs
`docker compose up --wait` and then `scripts/smoke.py`, so it only succeeds when every service
is genuinely usable.

### D-013 — Least-privilege environment per service
*M1 · 2026-11-01 · Accepted*

Compose doesn't pass `.env` wholesale (`env_file`) to containers. Each service lists the
variables it needs, so a provider key added for the gateway never reaches the Mini UMS API.
Python services read settings from the environment only (pydantic-settings).

### D-014 — Log masking from day one (rule 11)
*M1 · 2026-11-01 · Accepted*

Every log line is JSON on stdout and goes through `voiceserve_common.masking` first,
including uvicorn access logs, which contain query strings. Free text: Indian mobile numbers in
common formats and any run of 6+ digits are masked to `****` + last two digits. Fixed width,
so the length isn't revealed. Structured fields: secrets (`password`, `otp`, `*_token`,
`authorization`, ...) become `[REDACTED]`; identifiers (`student_id`, `phone*`, ...) keep only
their last two characters. Short numbers (ticket IDs, dates, times, latencies) survive, so logs
stay useful. Known gap: numbers spoken as words in transcripts aren't caught. The
student-ID pattern is tightened in M2 once `conventions.yaml` fixes the ID format.

### D-015 — Secret scanning in two places
*M1 · 2026-11-01 · Accepted*

gitleaks runs as a pre-commit hook (`make hooks`) and on full git history in CI. Verified
locally: a staged fake GitHub token is blocked.

### D-016 — GNU Make on Windows; recipes portable across shells
*M1 · 2026-11-01 · Accepted*

`make` is the one-command interface (brief M1). On Windows it's GNU Make 4.4.1 via winget
(`ezwinports.make`). Recipes only call real executables (`docker`, `uv`, `npm`) with plain
arguments, and `help` uses make's `$(info)`, so the same Makefile works under `sh` and
`cmd.exe`. Tested from Git Bash and PowerShell.

### D-017 — LF line endings everywhere
*M1 · 2026-11-01 · Accepted*

`.gitattributes` forces LF. Dockerfiles, shell snippets and the Makefile run inside Linux
containers; CRLF would break them on Windows machines with `core.autocrlf=true`.

### D-018 — Mirror the real portal's structure, not its identity
*M2 · 2026-11-01 · Accepted*

Univra copies the real UMS layout, flows and menu groups (recorded in
`docs/reference/ums-structure.md`, observed read-only from a student's own session). It keeps
its own name, logo and colours, and names tied to one university are made neutral. A local page
that looks exactly like a real university login and asks for a password would be a phishing
look-alike.

### D-019 — The browser never holds the API token
*M2 · 2026-11-01 · Accepted*

Next.js server code (pages and server actions) calls the Mini UMS API; the session token lives
in an httpOnly, SameSite=Lax cookie that page scripts, including the voice widget, can't read.
`proxy.ts` only redirects visitors without a cookie; the API checks the token on every call, and
a rejected token goes through `/session-expired`, which clears the cookie. `Secure` is switched
on with `SESSION_COOKIE_SECURE=true` behind https.

### D-020 — Pages stream; nothing calls the API at build time
*M2 · 2026-11-01 · Accepted*

With Cache Components on, each page prerenders a static shell and streams API data behind
`<Suspense>` boundaries, so cards load independently. Public reads wait for a request
(`connection()`); the menu and RMS catalogues are then cached in the server for hours.
`next build` passes with the API unreachable, which is how the Docker image is built.

### D-021 — RMS is a standalone module
*M2 · 2026-11-01 · Accepted*

As in the real portal, RMS has its own header and page outside the portal shell, declarations
are accepted with one "Agree & Proceed", and history uses Total/Open/Closed filters with
full-width request cards. The browser makes one idempotency key per logical request
(`crypto.getRandomValues`, which also works over plain http), reuses it on retry and on "log it
anyway", and drops it when the request changes.

### D-022 — Quick Links are per-browser pins
*M2 · 2026-11-01 · Accepted*

The real portal's Quick Links menu holds each student's own pinned pages. Univra stores pins in
`localStorage` (pinned from the menu search), so they don't follow the student to another
device. Server-side storage can come later if the agent needs to read them.

### D-023 — The API contract is a committed OpenAPI file
*M2 · 2026-11-01 · Accepted*

`docs/api/openapi.json` is generated from the app (`make openapi`) and committed. A test fails
whenever the app's schema differs from it, so any API change is a visible, reviewed diff;
the voice agent's adapters (M3/M4) are written against this file. A second test checks at
the contract level that no `/me` route accepts a student identifier (rule 1).

### D-024 — Browser tests run against the real stack
*M2 · 2026-11-01 · Accepted*

Playwright drives the Compose stack, not a mocked server, because the flows under test cross
the web app, the API and Postgres. The tests change data, so `make e2e` (and CI) re-seed first
and run them one at a time. Locally they use the installed Chrome (no browser download);
CI installs Playwright's Chromium. One persona's session is saved once and reused; the saved
file holds a session cookie, so it is git-ignored and excluded from Docker build contexts.

### D-025 — Voice sessions start on the Mini UMS server
*M3 · 2026-11-01 · Accepted*

The widget calls `POST /api/voice/session` on the page it is embedded in. That Next.js route
reads the httpOnly session cookie and hands the API token server-to-server (internal key) to
the gateway and orchestrator, which keep it in Redis with the voice session. The browser only
receives a LiveKit room token and an opaque session id. Identity stays with the authenticated
session (rule 1), and the agent calls the Mini UMS API as that student without any API change.

### D-026 — LiveKit Agents worker for audio; the orchestrator owns the conversation
*M3 · 2026-11-01 · Accepted*

The brief's default. A LiveKit Agents worker (gateway image, its own Compose service) handles
VAD, end-of-turn detection, STT, TTS and interruptions. For each finished turn it calls the
orchestrator's streaming turn API instead of an LLM, so voice and the text fallback share one
code path. Barge-in = LiveKit's interruption plus cancelling the orchestrator stream.

### D-027 — M3 providers: Deepgram for speech, Claude Haiku for intent
*M3 · 2026-11-01 · Accepted for M3; revisited in M5*

English only in M3, so one Deepgram account covers both streaming STT and TTS. Intent and entity
extraction uses a small hosted model with tool calling (Claude Haiku). The brief asks to pick STT
and TTS per language by benchmarking recorded speech; that happens in M5 with Hindi, Punjabi and
Hinglish, and may change these choices. Every provider sits behind an interface.

### D-028 — Replay mode and the budget guard live in the provider layer
*M3 · 2026-11-01 · Accepted*

`REPLAY_MODE=true` swaps every provider for recorded fixtures (cost 0), so CI and demos are
free and deterministic. In live mode each call first asks the budget guard: today's spend
(Redis, keyed by IST date) plus the call's estimate must stay under `DAILY_BUDGET_USD`, otherwise
the call is refused and the student hears a polite "voice is paused for today". Actual cost is
recorded after the call from a price table in config.

### D-029 — M3 replies are templates filled from tool output
*M3 · 2026-11-01 · Accepted*

The LLM only extracts intent and entities as structured output. The spoken reply and the card are
built from the API's numbers by code, so every number is grounded by construction (rule 4) and
replies are fast. Free-form LLM wording, and the number-grounding guard that checks it, arrive in
M4.

### D-030 — Latency in logs; Langfuse Cloud when configured
*M3 · 2026-11-01 · Accepted (decides D-010)*

Every turn logs per-stage timestamps and keeps the last 1,000 in Redis for `make latency`.
Tracing goes to Langfuse Cloud only when its keys are set; self-hosting Langfuse (four or more
containers) isn't worth it for this project.

### D-031 — The widget bundles the LiveKit client
*M3 · 2026-11-01 · Accepted*

Voice needs WebRTC, so `livekit-client` is bundled into `widget.js`, keeping the brief's "single
embeddable script". The bundle grows from ~3 KB to ~570 KB (188 KB gzipped, now served
compressed). Loading the voice part lazily would need a second file; worth it only if page
weight becomes a problem.

### D-032 — The voice worker shares LiveKit's network namespace locally
*M3 · 2026-11-01 · Accepted for local dev*

`livekit-server --dev` advertises 127.0.0.1 for media. A worker in its own container would try
to reach itself there, so the `gateway-worker` service uses `network_mode: service:livekit`. On
LiveKit Cloud (or a server with a real node IP) this isn't needed; the worker then just
needs `LIVEKIT_URL`.

### D-038 — The public demo runs as one container on a free Hugging Face Space
*Deployment · 2026-11-01 · Accepted*

A free host with no card was needed. Hugging Face Spaces run a Docker image for free (2 vCPU,
16 GB RAM) but expose one HTTP port and nothing else. So the demo uses an all-in-one image
(`infra/deploy/huggingface/`): Postgres + pgvector, Redis, the three Python services, the
portal and the widget under supervisord, with Caddy on the one port. Everything but Caddy
listens on 127.0.0.1. Hugging Face terminates HTTPS, so session cookies are `Secure`.

Trade-offs, acceptable for a demo of synthetic data:
- The database lives in the container and is re-seeded on every restart. Spaces also sleep
  after 48 hours without visitors.
- One environment for all processes, so the per-service variable split (D-013) doesn't apply
  inside it. Provider keys are Space secrets.
- WebRTC media needs ports a Space can't open, so voice requires LiveKit Cloud (free tier):
  set `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` and `DEEPGRAM_API_KEY` as Space
  secrets. Until then the assistant is text-only.

The Docker Compose stack stays the reference setup (and what CI tests). `make deploy-space`
publishes the committed tree, never uncommitted files.

### D-039 — Until a free host fits, the public link is this laptop behind a Cloudflare tunnel
*Deployment · 2026-11-02 · Accepted*

Docker Spaces turned out to need a paid Hugging Face plan, so D-038's image runs on the
laptop instead and `make share` opens a Cloudflare quick tunnel to it: free, no account, https.
The tunnel carries HTTP only, so voice media goes through LiveKit Cloud (free tier) as on a
Space, and Deepgram does speech. `make share` reads those keys from the git-ignored `.env` and
passes them to the container through a temporary file, never the command line.

- The link changes with each new tunnel and works only while the laptop is awake and
  online. Run again while the tunnel is up, `make share` replaces the container and the
  link stays.
- The container's worker registers under its own agent name (`voiceserve-share`). Otherwise
  LiveKit could hand a call from the public link to the `make up` worker, which doesn't know
  that session and leaves.
- The image installs dependencies before copying the source, with uv and npm caches mounted,
  so code changes rebuild in seconds. It also lets a build get through a network that breaks
  some downloads: on campus Wi-Fi a firewall intercepts a share of HTTPS connections, and
  each retry fetches only what is still missing.

### D-040 — Speech recognition tuned for push-to-talk and Indian English
*Voice · 2026-11-02 · Accepted*

The first real test misheard a student badly ("Twenty one. For this morning, what are you?").
Deepgram never finished the transcript after the "done" tap: the mic stayed attached for
barge-in, so room noise kept the utterance open, and after 2 seconds the agent answered from
the interim guess. Three changes:

- `end_turn` detaches the mic before committing, as LiveKit's push-to-talk recipe does. The
  session then pushes silence, Deepgram finalises at once, and the wait allows 5 seconds. The
  mic is attached again while the agent speaks, so talking over it still interrupts. If nothing
  was heard, the widget says so rather than wait on "Thinking…".
- Speech-to-text runs as Indian English (`STT_LANGUAGE=en-IN`). Other languages come with M5.
- Nova-3 key terms bias recognition toward portal words (attendance, RMS, hostel…) and the
  student's own course titles, which the orchestrator now returns with the session.

While the agent is thinking the mic button is disabled, so a late "done" tap, after the agent
already heard the pause, can't barge in on its own answer.

### D-041 — Languages without a model: rules in, templates out
*M5 · 2026-12-07 · Accepted*

No paid model or speech budget is confirmed, so Hindi, Hinglish and Punjabi run on code:
- **Understanding:** per-turn detection from script and marker words; the transcript is turned
  into an English working form (phrases, then words, then number words to digits) that the
  existing intent rules read (`language/`). Hybrid strategy (brief §8): understand in English,
  reply in the student's language.
- **Replies:** each English reply template has a Hindi (Devanagari) and a Hinglish version
  (`localize.py`). Values captured from the English sentence (amounts, counts, dates, IDs)
  are carried over unchanged, so rule 4 holds in every language; a sentence without a
  template stays English rather than being guessed.
- **Sticky language:** two turns in a row, or an explicit "Hindi mein bolo".
- **"kal" means tomorrow.** In this assistant's questions (classes, exams, leave) "yesterday"
  is rare; recorded as an assumption, revisited with the M7 utterance set.

Known limits, reported honestly: Punjabi is understood (Gurmukhi and romanised) but answered
in English until Punjabi templates exist; text-to-speech voices are English-first, so spoken
Hindi replies need an Indian-language TTS (e.g. Sarvam) once a budget allows. The LLM classifier,
when a key is set, remains the better path for free-form mixed speech.

### D-042 — Rulebook: keyword retrieval and verbatim quotes, before any model
*M5 · 2026-12-07 · Accepted (vector + re-rank is the M7 ablation)*

Policy answers come from three dated documents written for this project (`rag/.../docs/`,
marked synthetic): Attendance Policy, Examination Policy, Hostel Rules. Each is split at its
numbered sections; questions are matched with BM25 (title and heading counted twice) plus a
small, explicit table of equivalent word forms (attendance/attend, eligible/eligibility,
timings/time). The answer is the best section's one or two most relevant sentences **quoted
word for word**, with document, section and issue date, so nothing is generated and every
number is the document's. When the best section covers less than 60% of the question's
terms, the assistant says it isn't sure and offers to log the question as an RMS request,
through the same confirm-before-write flow.

The brief's pipeline (multilingual embeddings in pgvector, hybrid with full-text, RRF,
cross-encoder re-rank) needs an embedding model; it is built and compared against this
baseline in M7. Hindi and Hinglish questions reach the rulebook through the language layer;
the quoted rule stays in the document's English.

### D-043 — Frustration: free, explainable signals fused by probabilistic OR
*M6 · 2026-12-07 · Accepted (re-tuned on the M7 evaluation set)*

Each turn gets three 0-1 signals with no model or paid service: text tone (small negative and
positive word lists in English, Hindi, Hinglish and Punjabi), lexical urgency ("third time",
"jaldi", repeated punctuation, capitals) and conversation (consecutive failed turns, the same
question repeated). They are fused as 1 − Π(1 − sₖ)^(wₖ / max w) with the plan's weights
(text 0.4, lexical 0.2, conversation 0.3; prosody 0.1 is reserved and contributes 0), so one
strong signal is enough and the score stays explainable. Escalation: score ≥ 0.65, an
explicit request for a person, or two failed turns in a row. Safety words bypass the score
and escalate at once with HIGH priority. A request to change language is never a failure.

### D-044 — Staff desk: hand-off package in Redis, live over SSE, dashboard as BFF
*M6 · 2026-12-07 · Accepted*

After every turn the orchestrator updates the conversation in Redis and, on escalation,
stores one hand-off package per conversation (a new safety concern always adds one): a
three-line summary, extracted details, language, the frustration trace and a suggested next
step. Events go out on a Redis channel and the orchestrator's internal `/staff/stream` (SSE).
The staff dashboard is a backend-for-frontend: the browser never holds the internal key; it
signs staff in with an HMAC-signed cookie (demo accounts `admin` and `viewer`, from env) and
masks student IDs for viewers on the server, including inside the live stream (rule 11).

### D-045 — Nudges: built by code from the student's own data, behind a badge
*M6 · 2026-12-07 · Accepted*

When a signed-in page loads, the widget asks the portal for reminders; the portal asks the
orchestrator with the student's token. Rules: a fee overdue (high) or due within 7 days, a
course below the attendance line (high; the lowest is named), an assignment due today or
tomorrow. The text is templated from the API's numbers (rule 4). A badge on the mic button
counts reminders not yet seen in this browser session; opening the panel lists them, most
urgent first, and tapping one asks the matching question through the normal turn path. No
push notifications and nothing stored server-side. The ticket board and analytics are left for
after M7 unless time allows.

### D-046 — Escalate on a request for a person or a safety event, not on a mention
*Hardening · 2026-12-09 · Accepted (amends D-043)*

Bare words in the person and safety lists raised false hand-offs: "Who is the hostel warden?"
read as asking for a person, and "What is the fire safety rule?" raised a HIGH safety alert.
The person list now needs a request ("talk to the warden", "connect me to staff", "call me
back"); fire and smoke need an event ("there is a fire", "smoke coming from…", "aag lagi").
Ragging, harassment, self-harm and medical words stay single words: a missed one costs more
than a false alarm.

### D-047 — Back-end host ports listen on localhost only
*Hardening · 2026-12-09 · Accepted*

`make up` published Postgres, Redis (no password), the three APIs and the staff dashboard on
every interface, with dev-default keys, so anyone on the same Wi-Fi could reach them. They are
now bound to 127.0.0.1. The portal, the widget and LiveKit stay reachable from other devices
(`LIVEKIT_NODE_IP` exists for that). The public demo image already sets `ENVIRONMENT=prod` and a
random internal key, and doesn't ship the dashboard.

### D-048 — By voice, a similar open request gets a note, not a second request
*Hardening · 2026-12-09 · Accepted (as planned in M4 part 3)*

When a similar request is already open, the assistant now offers to add what the student said
to it as a note, read back with its own yes, instead of "log a new one anyway". The notes API
takes no idempotency key, so a note that fails in transit is reported ("check RMS History
before trying again") and never retried; one attempt can't add it twice. A second request of
the same kind can still be logged from the RMS page, which offers both choices.

### D-049 — M7 fix round: hedged answers are never a yes; wider emergency and person lists
*M7 · 2026-12-09 · Accepted (amends D-043 and D-046)*

The M7 simulator found that "not sure" confirmed a write, because "sure" is a yes word; a yes
word under "not" now means "not confirmed" (rule 2). The held-out escalation set showed missed
self-harm statements, medical emergencies, violence and threats, and requests such as "connect
me to the hostel warden" (D-046 wanted the article right before the person). The lists now
cover those in all four languages and allow one describing word before the person. These
changes were made after reading held-out misses, so plan.md M7 reports the escalation figures
with that caveat. The seed's "fee due soon" instalment moved from 10 to 5 days, inside the
assistant's 7-day reminder window.
