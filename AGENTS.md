# AGENTS.md — TradePilot AI

Project context and conventions for every coding assistant session. Read this before making changes.

## What this project is

TradePilot AI — standalone SaaS for AI-assisted stock analysis, risk assessment, and market news.
US market first, India fast-follow (post-legal). Pricing tiers: Free $0 / Pro $19 / Premium $49.

**Current milestone:** Week 1–2 foundations (repo, infra, auth). Stock Analysis Agent is Week 3–5
and gets its own plan — do NOT start building agents unless explicitly asked.

Design docs (SRS, TDD, DDD, SAD): drop them into the repo's `docs/` folder and reference
them from there. Cite sections when implementing ("per TDD §12").

## Hard rules

- **Never touch the AgentForge repo.** It is a separate portfolio project. If a task seems to
  require it, stop and ask.
- **Python 3.12 via uv, always.** System Python is 3.14 — never use it for this project.
  Never use pip directly; use `uv add`, `uv sync`, `uv run`.
- **npm only** for JS (no pnpm/yarn/bun — not installed).
- **All 13 DDD tables stay in the schema.** MVP-wired: users, refresh_tokens,
  verification_tokens, subscriptions, usage_logs, audit_logs, stock_analysis_cache,
  news_articles. Created-but-not-wired (v1.5): portfolios, holdings, trades,
  learning_documents, user_preferences. Do not drop or "clean up" the unwired ones.
- **Never commit `.env`** or any secrets. `.env.example` is the template.
- **Keep abstractions swappable:** market data goes behind `MarketDataProvider`
  (yfinance dev → EOD/Polygon at launch); vectors behind `VectorStore`
  (ChromaDB now → Qdrant Phase 2); LLM calls through LiteLLM (DeepSeek primary).

## Architecture decisions (already made — don't relitigate)

- Auth is **backend-issued JWT, not NextAuth** (deliberate TDD deviation, owner-approved):
  access 15 min / refresh 30 days, rotation on every refresh, reuse detection revokes all
  sessions, Argon2 hashing, opaque refresh tokens stored as SHA-256 hashes only.
- Tier enforcement via the `require_tier` dependency in `backend/app/core/deps.py`.
- Audit log written on every auth mutation.
- Dev email is suppressed (`MAIL_SUPPRESS_SEND=true`): verification/reset tokens print in
  backend logs.
- Known MVP shortcut: frontend keeps the refresh token in localStorage. Migrate to an
  httpOnly cookie before public launch (tracked in README).
- Deploy target: Railway for MVP, AWS at scale. Don't add AWS-specific code yet.

## Layout

```
backend/            FastAPI, Python 3.12, async SQLAlchemy 2.0, Alembic
  app/core/         config, security, database, deps
  app/models/       all 13 tables
  app/api/v1/       routers (auth, users)
  app/services/     business logic (auth_service)
frontend/           Next.js 15, TS strict, Tailwind v4, TanStack Query
  src/lib/api.ts    typed client, silent refresh
docker-compose.yml  postgres 16 + redis 7 + chromadb + backend
```

## Commands

```bash
# Infra
docker compose up -d postgres redis chromadb

# Backend (from backend/)
uv sync --all-groups
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8080
uv run pytest -q
uv run ruff check . && uv run black --check . && uv run mypy app

# Frontend (from frontend/)
npm install
npm run dev        # localhost:3000
npm run lint && npm run build
```

Health check: `curl localhost:8080/health` — postgres/redis/chromadb must all be "ok".

## Migrations

- Alembic autogenerate against the running Postgres; never hand-edit applied migrations.
- New tables/columns require a migration in the same PR as the model change.
- `alembic/env.py` imports `app.models` so the full 13-table metadata is always visible.

## Git workflow (TDD §18)

- `main` + `feature/*` branches. Small, focused commits with imperative messages.
- CI (GitHub Actions) must pass: Ruff, Black, MyPy, pytest (backend); ESLint, build (frontend).
- Coverage target ≥70% on backend as it grows; every new service gets tests.

## Style

- Backend: Black + Ruff, line length 100, full type hints, async everywhere,
  structlog for logging (no print, no bare logging).
- Frontend: strict TypeScript, Prettier, Tailwind utility classes, TanStack Query for
  server state (no ad-hoc useEffect fetching).
- Routers stay thin — business logic lives in `services/`.

## When unsure

Ask before: deleting anything, changing the schema, adding new dependencies, touching
auth/security logic, or doing anything outside the current milestone's scope.
