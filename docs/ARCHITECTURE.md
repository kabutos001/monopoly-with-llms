# Architecture Documentation

## System Overview

A local web app that lets an AI player (the agent) play Monopoly at a physical table. A React SPA next to the board talks to a FastAPI backend, which keeps the game as an append-only event log on disk and calls Anthropic or OpenAI and ElevenLabs.

```
┌──────────────┐     ┌──────────────┐     ┌──────────────────────────┐
│   Frontend   │────▶│   Backend    │────▶│ LLMs: parser, agent      │
│ React/Vite   │     │   FastAPI    │     ├──────────────────────────┤
│ Port 5173    │     │  Port 3000   │────▶│ ElevenLabs: Scribe, TTS  │
└──────────────┘     └──────┬───────┘     └──────────────────────────┘
                            │
                            ▼
                     ┌──────────────┐
                     │  saves/ dir  │
                     │  JSONL logs  │
                     └──────────────┘
```

PostgreSQL (host port 5435, 5432 inside Docker) stays in the stack for the template's `team_members` example. The game doesn't use it.

### Data Flow

1. A player clicks the mic, speaks and clicks again; the frontend sends the audio to `/api/voice/stt`
2. The transcript goes to the game API: the parser proposes events (static mode) or the agent updates the books (dynamic mode)
3. The reducer applies the events, the checker guards invariants, and the events are appended to the log
4. The frontend shows the new state and speaks the readback through `/api/voice/tts`

## Repository Structure

```
monopoly-with-llms/
├── frontend/              # React SPA (Vite + TypeScript)
│   └── src/
│       ├── api/           # API client functions (game, voice)
│       ├── pages/Table/   # The table display
│       ├── types/         # Shared TypeScript types
│       └── fonts/         # Self-hosted fonts (Plus Jakarta Sans)
├── backend/               # FastAPI API
│   ├── app/               # Application code
│   │   ├── game/          # Game core: board data, state, events, reducer, checker
│   │   ├── routers/       # API route handlers (game, voice, team_members)
│   │   ├── game_store.py  # JSONL persistence
│   │   ├── llm.py         # Provider-neutral tool loop (Anthropic, OpenAI)
│   │   ├── llm_parser.py  # Static-mode phrase parser
│   │   ├── agent.py       # Dynamic-mode bookkeeper
│   │   ├── decide.py      # Static-mode agent decisions
│   │   ├── config.py      # Settings from environment
│   │   ├── db.py          # Engine, session, declarative Base
│   │   ├── models.py      # SQLAlchemy models
│   │   ├── schemas.py     # Pydantic schemas
│   │   ├── errors.py      # Exception handlers
│   │   └── main.py        # FastAPI app entry point
│   ├── alembic/           # Database migrations
│   ├── tests/             # Pytest suite
│   ├── Makefile           # format, lint, typecheck
│   ├── pyproject.toml     # Dependencies (managed with uv)
│   └── uv.lock            # Pinned dependency lockfile
├── saves/                 # Game logs (gitignored)
├── docs/                  # Documentation
├── Makefile               # format, lint, build, check for both halves
└── docker-compose.yml     # Local orchestration
```

## Backend

**Tech stack**: FastAPI, SQLAlchemy 2.x, psycopg 3, Alembic, PostgreSQL 18.

### Concurrency Model

The database layer is **synchronous** — `create_engine` + `sessionmaker`, injected into route handlers via the `get_db` dependency. FastAPI runs plain `def` handlers in a threadpool, so synchronous database calls do not block the event loop. Use `async def` only for handlers doing genuinely concurrent external I/O (LLM/API calls over HTTP, WebSockets). Use plain `def` for database-only handlers.

### Routes

The game and voice routes are listed under [Game Core](#game-core). The rest is the template example:

- `GET /api/health`
- `GET /api/team-members`
- `GET /api/team-members/{member_id}`
- `POST /api/team-members`
- `PUT /api/team-members/{member_id}`
- `DELETE /api/team-members/{member_id}`

### Response Contracts

Success responses:

```json
{
  "data": { ... },
  "message": "Optional success message"
}
```

Error responses:

```json
{
  "error": "Error type",
  "message": "Human-readable error description"
}
```

Errors are produced centrally by `app/errors.py`, which registers handlers for `HTTPException`, `RequestValidationError` (returned as HTTP 400), and unhandled exceptions (HTTP 500).

Status codes in use: `200` OK, `201` Created, `400` validation error, `404` not found, `409` conflict (duplicate unique field), `500` internal error.

### Naming at the API boundary

Database columns are `snake_case`; JSON fields are `camelCase` (`git_handle` -> `gitHandle`, `created_at` -> `createdAt`). The translation happens in the router's `to_response` helper. Game JSON gets the same treatment through `CamelModel` aliases (`app/game/base.py`). Timestamps are serialized as ISO 8601 UTC strings.

## Game Core

`backend/app/game/` is pure Python with no I/O, so the API, the prompt builders and the tests all use the same code.

- `data/board_de.json`, `data/cards_de.json`: German classic board and cards (€ amounts), validated by `content.py` at import.
- `state.py`: `GameState` and house rules (official rules as defaults).
- `events.py`: event types as a discriminated union on `type`. The append-only log of these events is the source of truth.
- `reducer.py`: `apply(state, event)` does the arithmetic and raises `IllegalEvent` for events that contradict the state. `replay(events)` rebuilds the state, and `diff()` reports what each event changed.
- `checker.py`: invariants checked after every event (money conserved, building stock, even building, whole-group ownership). Raises `InvariantViolation`.

**Modes**, switched by a `mode_switched` event so undo can switch back:

- **Static:** the rules engine is the authority. The parser (`app/llm_parser.py`) turns a phrase into event tool calls, the app dry-runs them on a copy of the state, and nothing is saved until the table confirms the readback. The agent plays as a player: `decide.decision()` says when a decision waits for it (its buy, an auction it isn't leading, a trade offer to it, jail before its roll, the end of its move, a debt), and `decide.decide()` gets one `decide` tool call back with `speech`, `actions` and `notes`. Actions are events for the agent's player, dry-run through the reducer with up to two retries, then saved with a closing `agent_replied` event. The agent answers each situation once: it's asked again only after a new event or an undo that removes its reply. Trades with the agent go through `trade_proposed` → `trade_accepted`/`trade_declined`, and the reducer only lets the agent's own events make or accept its offers.
- **Model calls:** all three callers (`llm_parser.propose`, `decide.decide`, `agent.update`) go through `llm.run()`: system prompt, one user message, provider-neutral `Tool`s and a `judge` that checks each round's tool calls and returns the result or per-call feedback for a retry. The model name's prefix (`anthropic:` or `openai:`) picks the provider loop; provider errors become `ModelError` (502).
- **Dynamic:** the agent (`app/agent.py`) keeps the books. Its `state_updated` events apply straight away, and undo is the only safety net. The checker runs silently; switching back to static runs it for real and blocks the switch (409) if the books are broken.

**Persistence** (`app/game_store.py`): one game per process. Each game has an id (its start time, e.g. `20261121-173649-988136`) and its own folder `SAVES_DIR/<id>/` (gitignored `saves/` by default) holding the JSON-lines event log, banter and per-phrase metrics. On startup the newest game is resumed; a new game gets a new folder and nothing is ever moved or deleted.

**Game API** (`/api/game`):

- `GET /api/game`: state plus log, each entry with its changes, plus `agentDecision` (every snapshot carries it)
- `POST /api/game/proposals`: static mode, the parser's proposal, applies nothing
- `POST /api/game/events`: static mode, apply confirmed events, all or none
- `POST /api/game/updates`: dynamic mode, the agent's update, applied right away
- `POST /api/game/agent`: static mode, the agent makes the waiting decision; its actions apply
- `POST /api/game/mode`: switch between `static` and `dynamic`
- `POST /api/game/undo`: drop the last event, or `{eventId}` and everything after it
- `GET /api/game/metrics`
- `POST /api/game/reset`: archive the game and start a new one (`players` in turn order, `agent`: the AI's name, `rules`: house rules, or `debug`)
- `POST /api/game/banter`: transcribe a banter chunk and log it under the current turn

**Voice** (`app/routers/voice.py`): `POST /api/voice/stt` (Scribe) and `POST /api/voice/tts` (streamed MP3). Claude has no audio input or output, so all speech goes through ElevenLabs.

## Data Model

`team_members` table:

- `id` — string primary key, UUID4
- `name` — required
- `description` — nullable
- `git_handle` — required, unique
- `created_at` — timestamp, set by the database
- `updated_at` — timestamp, set by the application on update

## Frontend

**Tech stack**: React 19, Vite 7, TypeScript, Tailwind CSS 4.

**Key decisions**:

- Vite for fast HMR and optimized production builds
- Tailwind 4 with the `@theme` directive for design tokens (see `src/index.css`)
- Self-hosted fonts for GDPR compliance
- Native `fetch` for API calls (no axios dependency)

**Table display** (`src/pages/Table/`): the only page. `useGameState` owns the game state and the voice flow.

## Environment Variables

### Backend

| Variable                                        | Description                                               | Default                           |
| ----------------------------------------------- | --------------------------------------------------------- | --------------------------------- |
| `DATABASE_URL`                                  | PostgreSQL connection string (`postgresql+psycopg://...`) | Required                          |
| `PORT`                                          | Server port                                               | `3000`                            |
| `CORS_ORIGIN`                                   | Allowed frontend origin                                   | `http://localhost:5173`           |
| `ANTHROPIC_API_KEY`                             | Claude API key, for `anthropic:` models                   | Required for the defaults         |
| `OPENAI_API_KEY`                                | OpenAI API key, for `openai:` models                      | Required for `openai:` models     |
| `PARSER_MODEL`                                  | Static-mode phrase parser, `<provider>:<model>`           | `anthropic:claude-haiku-5-5`      |
| `AGENT_MODEL`                                   | The AI player in both modes, `<provider>:<model>`         | `anthropic:claude-haiku-5-5`      |
| `AGENT_EFFORT`                                  | Its effort (`low` … `max`)                                | `high`                            |
| `SAVES_DIR`                                     | Folder for game logs                                      | `<project root>/saves`            |
| `ELEVENLABS_API_KEY`                            | ElevenLabs key for speech-to-text and text-to-speech      | Required for voice                |
| `ELEVENLABS_VOICE_ID`                           | Readback voice                                            | Required for text-to-speech       |
| `ELEVENLABS_STT_MODEL` / `ELEVENLABS_TTS_MODEL` | ElevenLabs models                                         | `scribe_v1` / `eleven_flash_v2_5` |
| `ELEVENLABS_STT_LANGUAGE`                       | Fixed transcription language (e.g. `de`)                  | auto-detect                       |

### Frontend

| Variable       | Description          | Default                 |
| -------------- | -------------------- | ----------------------- |
| `VITE_API_URL` | Backend API base URL | `http://localhost:3000` |

## Docker Development

`docker-compose.yml` starts three services:

1. **postgres** — PostgreSQL 18 with health checks; the backend waits for it to report healthy
2. **backend** — FastAPI, runs `alembic upgrade head` on startup, exposes port 3000
3. **frontend** — Vite dev server, exposes port 5173

Volumes mount `backend/`, `frontend/src` and `saves/` into the containers, so both halves hot reload and game logs land on the host.
