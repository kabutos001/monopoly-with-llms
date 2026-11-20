# Architecture Documentation

## System Overview

Full-stack web application template: a React SPA talking to a FastAPI backend over HTTP, with PostgreSQL for persistence.

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│                 │     │                 │     │                 │
│    Frontend     │────▶│    Backend      │────▶│   Database      │
│   (React/Vite)  │     │   (FastAPI)     │     │   (PostgreSQL)  │
│   Port: 5173    │     │   Port: 3000    │     │   Port: 5435    │
│                 │     │                 │     │                 │
└─────────────────┘     └─────────────────┘     └─────────────────┘
```

Port 5435 is the host-side port for PostgreSQL; inside the Docker network the database listens on the standard 5432.

### Data Flow

1. User interacts with the React frontend
2. Frontend calls the backend API via fetch functions in `/api`
3. FastAPI validates the request and executes SQLAlchemy operations
4. PostgreSQL stores and returns data
5. Response flows back: Database -> SQLAlchemy -> FastAPI -> Frontend -> User

## Repository Structure

```
community-template/
├── frontend/              # React SPA (Vite + TypeScript)
│   └── src/
│       ├── api/           # API client functions
│       ├── pages/         # Page components
│       ├── types/         # Shared TypeScript types
│       ├── assets/        # Static assets
│       └── fonts/         # Self-hosted fonts (Plus Jakarta Sans)
├── backend/               # FastAPI API
│   ├── app/               # Application code
│   │   ├── routers/       # API route handlers
│   │   ├── config.py      # Settings from environment
│   │   ├── db.py          # Engine, session, declarative Base
│   │   ├── models.py      # SQLAlchemy models
│   │   ├── schemas.py     # Pydantic schemas
│   │   ├── errors.py      # Exception handlers
│   │   └── main.py        # FastAPI app entry point
│   ├── alembic/           # Database migrations
│   ├── tests/             # Pytest suite
│   ├── pyproject.toml     # Dependencies (managed with uv)
│   └── uv.lock            # Pinned dependency lockfile
├── docs/                  # Documentation
└── docker-compose.yml     # Local orchestration
```

## Backend

**Tech stack**: FastAPI, SQLAlchemy 2.x, psycopg 3, Alembic, PostgreSQL 18.

### Concurrency Model

The database layer is **synchronous** — `create_engine` + `sessionmaker`, injected into route handlers via the `get_db` dependency. FastAPI runs plain `def` handlers in a threadpool, so synchronous database calls do not block the event loop. Use `async def` only for handlers doing genuinely concurrent external I/O (LLM/API calls over HTTP, WebSockets). Use plain `def` for database-only handlers.

### Routes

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

Database columns are `snake_case`; JSON fields are `camelCase` (`git_handle` -> `gitHandle`, `created_at` -> `createdAt`). The translation happens in the router's `to_response` helper. Timestamps are serialized as ISO 8601 UTC strings.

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

## Environment Variables

### Backend

| Variable       | Description                                               | Default                 |
| -------------- | --------------------------------------------------------- | ----------------------- |
| `DATABASE_URL` | PostgreSQL connection string (`postgresql+psycopg://...`) | Required                |
| `PORT`         | Server port                                               | `3000`                  |
| `CORS_ORIGIN`  | Allowed frontend origin                                   | `http://localhost:5173` |

### Frontend

| Variable       | Description          | Default                 |
| -------------- | -------------------- | ----------------------- |
| `VITE_API_URL` | Backend API base URL | `http://localhost:3000` |

## Docker Development

`docker-compose.yml` starts three services:

1. **postgres** — PostgreSQL 18 with health checks; the backend waits for it to report healthy
2. **backend** — FastAPI, runs `alembic upgrade head` on startup, exposes port 3000
3. **frontend** — Vite dev server, exposes port 5173

Volumes mount source directories into the containers so both backend and frontend hot reload.
