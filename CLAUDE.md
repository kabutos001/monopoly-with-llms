# AI Agent Instructions - FastAPI React Template

This file provides context for AI coding agents (Claude Code, GitHub Copilot, OpenAI Codex/ChatGPT, Cursor, etc.).

## Project Overview

Full-stack application with separate frontend and backend:

- `/frontend` - React 19 + Vite 7 + TypeScript + Tailwind CSS 4
- `/backend` - FastAPI (Python 3.11+) + SQLAlchemy + Alembic + PostgreSQL

## Key Patterns

### Backend API Routes

Location: `/backend/app/routers/` or `/backend/app/main.py`

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Item
from ..schemas import ItemCreate, ItemResponse

router = APIRouter(prefix='/api/items', tags=['items'])

NOT_FOUND = {'error': 'Not found', 'message': 'Item not found'}


def get_item_or_404(item_id: str, db: Session) -> Item:
    """Fetch an item by id, or raise a 404."""
    item = db.scalar(select(Item).where(Item.id == item_id))

    if not item:
        raise HTTPException(status_code=404, detail=NOT_FOUND)

    return item


@router.get('')
def get_items(db: Session = Depends(get_db)) -> dict:
    """Get all items."""
    items = db.scalars(select(Item).order_by(desc(Item.created_at))).all()
    return {'data': [to_response(item).model_dump() for item in items]}


@router.post('', status_code=status.HTTP_201_CREATED)
def create_item(payload: ItemCreate, db: Session = Depends(get_db)) -> dict:
    """Create a new item."""
    item = Item(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return {'data': to_response(item).model_dump(), 'message': 'Item created successfully'}


@router.get('/{item_id}')
def get_item(item_id: str, db: Session = Depends(get_db)) -> dict:
    """Get a specific item."""
    return {'data': to_response(get_item_or_404(item_id, db)).model_dump()}
```

Key points:

- Use `APIRouter` for route organization
- Type hints for all parameters and return values
- Use Pydantic models for request/response validation
- Use `Session` with SQLAlchemy 2.0 `select()` — not the legacy `db.query()` API
- Use `Depends()` for dependency injection
- Raise `HTTPException` for errors, with a `{'error', 'message'}` detail dict
- Include docstrings for endpoints
- Register the router in `app/main.py` with `app.include_router(router)`

### When to use `async def`

- Use plain `def` for database-only handlers (the common case)
- Use `async def` only for handlers doing genuinely concurrent external I/O: LLM/API calls over HTTP (`httpx`, `anthropic`), or WebSocket endpoints
- Never mix: do not `await` a synchronous `Session` call

### LLM Calls

- Go through `app.llm.run()`, never an SDK client directly: pass provider-neutral `Tool`s and a `judge` that returns the result plus per-call feedback (or `None` when done)
- Model names are `<provider>:<model>` settings (`anthropic:` or `openai:`); catch `ModelError` (→ 502) and `Refused`

### Pydantic Schemas

Location: `/backend/app/schemas.py`

```python
from pydantic import BaseModel, Field, ConfigDict
from datetime import datetime
from typing import Optional

class ItemBase(BaseModel):
    """Base item schema."""
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)

class ItemCreate(ItemBase):
    """Schema for creating an item."""
    pass

class ItemUpdate(BaseModel):
    """Schema for updating an item."""
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)

class ItemResponse(ItemBase):
    """Schema for item response."""
    id: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
```

Key points:

- Use Pydantic v2 with `BaseModel`
- Separate schemas for Create, Update, and Response
- Use `Field()` for validation
- Use `ConfigDict(from_attributes=True)` for ORM mapping

### SQLAlchemy Models

Location: `/backend/app/models.py`

```python
import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class Item(Base):
    """Item model."""
    __tablename__ = 'items'

    id: Mapped[str] = mapped_column(
    String(36), primary_key=True, default=lambda: str(uuid.uuid4())
  )
  name: Mapped[str] = mapped_column(String(255), nullable=False)
  description: Mapped[str | None] = mapped_column(Text(), nullable=True)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), server_default=func.now()
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), server_default=func.now()
  )
```

Key points:

- Use SQLAlchemy 2.0+ style with `Mapped` and `mapped_column`
- Use `uuid.uuid4()` for IDs
- Always include `created_at` and `updated_at`
- Use timezone-aware `DateTime(timezone=True)` with `server_default=func.now()`
- Use appropriate column types (String, Text, Integer, Boolean, etc.)
- Add indexes for fields used in queries

### Frontend API Functions

Location: `/frontend/src/api/`

```typescript
const API_URL = import.meta.env.VITE_API_URL || "http://localhost:3000";

export interface Item {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  updated_at: string;
}

export interface ItemCreate {
  name: string;
  description?: string;
}

export async function getItems(): Promise<Item[]> {
  const response = await fetch(`${API_URL}/api/items`);
  if (!response.ok) {
    throw new Error(`Failed to fetch items: ${response.statusText}`);
  }
  return response.json();
}

export async function createItem(data: ItemCreate): Promise<Item> {
  const response = await fetch(`${API_URL}/api/items`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    throw new Error(`Failed to create item: ${response.statusText}`);
  }
  return response.json();
}
```

Key points:

- Use native `fetch` API
- Define TypeScript interfaces matching backend Pydantic schemas
- Check `response.ok` and throw errors
- Use proper HTTP methods (GET, POST, PUT, DELETE)
- Include `Content-Type` header for JSON requests

## Coding Standards

### Python (Backend)

- Formatter: Ruff (configured in `pyproject.toml`)
- Linter: Ruff
- Type checker: mypy
- Imports: Sorted with isort rules (E, F, I)
- Docstrings: Use for all public functions, classes, and modules
- Async: Use `async def` only for external HTTP/LLM/WebSocket I/O; use plain `def` for database handlers

### TypeScript (Frontend)

- **Quotes**: Single quotes
- **Semicolons**: Yes
- **Line width**: 100 characters
- **Indentation**: 2 spaces
- **Trailing commas**: ES5 style
- **Import order**: External deps first, then relative

## Naming Conventions

### Python (Backend)

| Item             | Convention       | Example             |
| ---------------- | ---------------- | ------------------- |
| Files            | snake_case       | `team_members.py`   |
| Classes          | PascalCase       | `TeamMember`        |
| Functions        | snake_case       | `get_team_member()` |
| Variables        | snake_case       | `team_member`       |
| Constants        | UPPER_SNAKE_CASE | `MAX_RETRIES`       |
| Pydantic models  | PascalCase       | `TeamMemberCreate`  |
| Database tables  | snake_case       | `team_members`      |
| Database columns | snake_case       | `git_handle`        |
| Router tags      | lowercase        | `'team-members'`    |

### TypeScript (Frontend)

| Item                  | Convention            | Example                |
| --------------------- | --------------------- | ---------------------- |
| React components      | PascalCase            | `TeamMemberCard.tsx`   |
| Utility files         | camelCase             | `formatDate.ts`        |
| API files             | kebab-case            | `team-members.ts`      |
| TypeScript interfaces | PascalCase            | `TeamMember`           |
| Type request/response | PascalCase            | `TeamMemberCreate`     |
| Variables             | camelCase             | `teamMember`           |
| CSS classes           | kebab-case (Tailwind) | `bg-template-blue-500` |

## Commands

### Both (project root)

| Command       | Description                                   |
| ------------- | --------------------------------------------- |
| `make format` | Format backend (Ruff) and frontend (Prettier) |
| `make lint`   | Lint backend (Ruff) and frontend (ESLint)     |
| `make build`  | Build the frontend                            |
| `make check`  | Lint, then type check the backend             |
| `make all`    | format, lint, build, check                    |

### Backend (Python)

| Command                                           | Description                   |
| ------------------------------------------------- | ----------------------------- |
| `cd backend`                                      | Navigate to backend directory |
| `uv sync`                                         | Install dependencies          |
| `uv sync --extra dev`                             | Install with dev dependencies |
| `uv run uvicorn app.main:app --reload`            | Start dev server              |
| `uv run pytest`                                   | Run tests                     |
| `make lint`                                       | Lint code                     |
| `make lint-fix`                                   | Fix lint issues               |
| `make format`                                     | Sort imports and format code  |
| `make typecheck`                                  | Type check                    |
| `uv run alembic revision --autogenerate -m "msg"` | Create migration              |
| `uv run alembic upgrade head`                     | Run migrations                |

### Frontend (TypeScript)

| Command          | Description                    |
| ---------------- | ------------------------------ |
| `cd frontend`    | Navigate to frontend directory |
| `npm install`    | Install dependencies           |
| `npm run dev`    | Start dev server               |
| `npm run build`  | Build for production           |
| `npm run lint`   | Run ESLint                     |
| `npm run format` | Format with Prettier           |

### Docker

| Command                         | Description             |
| ------------------------------- | ----------------------- |
| `docker compose up`             | Start all services      |
| `docker compose up postgres -d` | Start only database     |
| `docker compose down`           | Stop all services       |
| `docker compose down -v`        | Stop and remove volumes |

## Adding Features

### Backend

1. **Model**: Create SQLAlchemy model in `/backend/app/models.py`
2. **Schema**: Create Pydantic schemas in `/backend/app/schemas.py`
3. **Migration**: Run `uv run alembic revision --autogenerate -m "add feature"` and `uv run alembic upgrade head`
4. **Router**: Create router in `/backend/app/routers/` or add to `/backend/app/main.py`
5. **Register**: Include router in main app: `app.include_router(router)`

### Frontend

6. **Types**: Define TypeScript interfaces in API file or separate types file
7. **API client**: Create functions in `/frontend/src/api/`
8. **UI**: Build React components using the API functions

### Tests

9. **Backend**: Add tests to `/backend/tests/`; run with `uv run pytest`

### Full Stack Example

```bash
# Backend
cd backend
# 1. Add model to app/models.py
# 2. Add schemas to app/schemas.py
# 3. Generate migration
uv run alembic revision --autogenerate -m "add team_members"
uv run alembic upgrade head
# 4. Add router to app/routers/team_members.py
# 5. Register in app/main.py

# Frontend
cd frontend
# 6. Add types and API functions to src/api/team-members.ts
# 7. Create page + components in src/pages/TeamMembers/
```

## Frontend Development Guidelines

- Use Tailwind CSS utility classes
- Font: Plus Jakarta Sans (via `font-sans` class)
- Custom theme values are defined in `index.css` using the `@theme` directive
- Maintain components that you create small, extract new functionality to new components.
- When you are declaring types needed in the component, extract them to separate types.ts file in the directory next to the component itself
- When you are declaring constants needed in the component, extract them to separate constants.ts file in the directory next to the component itself.
- If your component uses utility functions independent from component state logic, extract them to separate utils.ts file in the directory next to the component itself.
- If your component has several state variables, use useReducer hook with actions to extract functionality.
- If your component is mapping some jsx code to a list of items, extract that code to a separate sub-component.

## Do Not

### Backend

- Block the event loop inside an `async def` handler (use plain `def` for sync database work)
- Commit `.env` files (create `.env.example` instead)
- Use `print()` for logging (use FastAPI's logger or `logging` module)
- Ignore type hints (mypy should pass)
- Use the legacy `db.query()` API (use SQLAlchemy 2.0 `select()` instead)

### Frontend

- Commit `.env` or `.env.local` files (use `.env.example`)
- Use inline styles (use Tailwind classes)
- Use `require()` (use ES imports)
- Use `any` type without justification

### General

- Commit sensitive data (API keys, passwords, tokens)
- Modify auto-generated files (Alembic migrations after creation)

## Project Structure Details

### Backend Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI app, routers registration
│   ├── config.py         # Settings from environment variables
│   ├── db.py             # Engine, session, declarative Base
│   ├── errors.py         # Centralized exception handlers
│   ├── models.py         # SQLAlchemy models
│   ├── schemas.py        # Pydantic schemas
│   └── routers/          # API routers
│       ├── __init__.py
│       ├── game.py
│       └── voice.py
├── alembic/              # Database migrations
├── tests/                # Tests
├── pyproject.toml        # Python dependencies
└── uv.lock               # Lock file
```

### Frontend Structure

```
frontend/
├── src/
│   ├── api/              # API client functions
│   ├── pages/            # Page components (with local components/, types.ts, ...)
│   ├── types/            # Shared TypeScript types
│   ├── assets/           # Static assets
│   ├── fonts/            # Self-hosted fonts
│   ├── index.css         # Tailwind theme (@theme directive)
│   ├── App.tsx
│   └── main.tsx
├── public/               # Static assets
├── package.json
└── vite.config.ts
```

## Documentation Checklist

When making changes, update documentation if:

- [ ] New environment variables → Update README.md, docs/ARCHITECTURE.md and .env.example files
- [ ] New patterns or conventions → Update CLAUDE.md
- [ ] Architectural changes → Update docs/ARCHITECTURE.md
- [ ] New dependencies → Document in README.md why they were added
