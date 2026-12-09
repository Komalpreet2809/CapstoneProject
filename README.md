# VoiceServe

A voice-first assistant for a university student portal. A student taps a mic button on any
portal page and speaks in English, Hindi, Punjabi or Hinglish. The assistant reads their data,
files requests after explicit confirmation, tracks those requests, answers policy questions
with citations, and opens any portal page.

It runs against the **Mini UMS**, a self-built portal with fully synthetic data. No real
university system or student data is ever used.

**Status:** M1–M6 done; M7 (evaluation) is next. The assistant answers attendance, fees,
timetable, exams and assignments, opens portal pages, files RMS requests and hostel leave after
an explicit yes, tracks them, and answers rulebook questions with citations, in English, Hindi,
Hinglish and Punjabi. Staff see live conversations and hand-offs on the dashboard. See [docs/plan.md](docs/plan.md) for
milestones, [docs/architecture.md](docs/architecture.md) for how a voice turn flows, and
[docs/decisions.md](docs/decisions.md) for design decisions.

## Quick start

Prerequisites: Docker (with Compose v2), GNU Make, [uv](https://docs.astral.sh/uv/), and
Node 24 for local JS work.

```sh
make up      # build and start everything, wait until healthy, run smoke checks
```

| What | URL |
|---|---|
| Mini UMS (student portal) | http://localhost:3000 |
| Staff dashboard (live conversations, hand-offs, service status) | http://localhost:3001 |
| Mini UMS API docs | http://localhost:8001/docs |
| Orchestrator / gateway API docs | http://localhost:8002/docs, http://localhost:8003/docs |
| Widget bundle | http://localhost:4100/widget.js |

`.env` is optional; copy `.env.example` to change ports or add provider keys later.

Log in to the Mini UMS with any demo account listed on its login page (development only).
All data is synthetic; `make seed` resets it.

### The voice assistant

Tap the mic button (bottom right) or type a question, e.g. *"Am I short in any course?"* or
*"How many classes can I miss in CSE 316?"*.

- **No keys:** typing works; intent comes from free keyword rules. Voice says it isn't set up.
- **Voice:** put `DEEPGRAM_API_KEY` (speech in and out) in `.env`, and optionally
  `ANTHROPIC_API_KEY` (intent), then `make up`. Paid calls stop at `DAILY_BUDGET_USD` a day.
- **Replay mode:** `REPLAY_MODE=true make up` runs voice with recorded transcripts and a tone
  for speech, free and offline (this is what CI uses). It "hears" the recorded questions in
  order, whatever you say.
- `make latency` prints p50/p95 per pipeline stage.

On Windows, install the tools with `winget install ezwinports.make` and
`winget install astral-sh.uv` (then open a new terminal), and start Docker Desktop before
running `make up`. The Makefile works from PowerShell, cmd and Git Bash.

## Everyday commands

| Command | Does |
|---|---|
| `make up` / `make down` | Start (and verify) / stop the stack; data is kept |
| `make logs s=gateway` | Follow one service's logs (omit `s=` for all) |
| `make smoke` | Check every service is up and ready |
| `make install` | Install Python and JS dependencies for local development |
| `make test` | Python tests (API tests use the `make up` database) |
| `make e2e` | Re-seed, then run the browser tests against the running stack (uses installed Chrome; `E2E_CHANNEL=` for Playwright's Chromium) |
| `make seed` | Replace the Mini UMS data with fresh synthetic data |
| `make latency` | p50/p95 per voice pipeline stage from recent turns |
| `uv run --all-packages python -m voiceserve_eval` | Run the evaluation and write `docs/eval/report.md` (add `--extra ablation` for dense retrieval) |
| `make share` | Public https demo link to this laptop (all-in-one image + Cloudflare quick tunnel; needs `cloudflared`) |
| `make openapi` | Regenerate the frozen API contract `docs/api/openapi.json` after a deliberate change |
| `make lint` | ruff, mypy, eslint, tsc |
| `make fmt` | Auto-format Python |
| `make hooks` | Install pre-commit hooks (secret scan, ruff, file hygiene) |
| `make clean` | Stop and **delete** the database volume |

## Layout

```
apps/
  mini_ums_api/   FastAPI: Mini UMS data API, auth, adapters, seed generator
  mini_ums_web/   Next.js: Mini UMS front end
  widget/         Embeddable voice widget (one framework-free JS file)
  gateway/        Realtime audio: LiveKit, VAD, barge-in
  orchestrator/   LangGraph agent, tools, guardrails, prompts
  dashboard/      Next.js: staff dashboard
libs/common/      Shared Python: settings, masked JSON logging, health checks
rag/              Rulebook ingestion, retrieval, re-ranking          (M5)
language/         Language detection, normalisers, strategies       (M5)
sentiment/        Frustration scoring                                (M6)
eval/             Datasets, metrics, simulator, reports              (M7)
infra/            Dockerfiles, Postgres init
docs/             Plan, decisions, architecture
```

## Ground rules

The full list is in the project brief; the ones that shape every change:

- Safety and correctness first, then measured results, then features.
- Synthetic data only, no real branding, never connect to a real UMS.
- `student_id` comes only from the authenticated session, never from the model.
- Every write is read back and needs an explicit yes; every write is idempotent.
- Secrets live in `.env` only; logs mask IDs, phone numbers, OTPs and tokens.
