# TradePilot AI

AI-assisted stock analysis, risk assessment, and market news. US-first, India fast-follow.

**Status: Week 1–2 foundations** — monorepo, Docker infra, full auth, dashboard shell.
Stock/Risk/News agents land in the next milestones.

## Stack

| Layer | Tech |
|---|---|
| Backend | FastAPI · Python 3.12 (via uv) · async SQLAlchemy 2.0 · Alembic |
| Auth | Argon2 · JWT (15 min access / 30 day refresh, rotation + reuse detection) · Google OAuth |
| Data | PostgreSQL 16 · Redis 7 · ChromaDB (behind future VectorStore abstraction) |
| Frontend | Next.js 15 · TypeScript · Tailwind v4 · TanStack Query |
| LLM (Week 3+) | DeepSeek primary via LiteLLM fallback |

## Quick start

```bash
cp .env.example .env          # then set JWT_SECRET: openssl rand -hex 32

# 1. Infra
docker compose up -d postgres redis chromadb

# 2. Backend
cd backend
uv python install 3.12
uv sync --all-groups
uv run alembic revision --autogenerate -m "initial 13-table schema"
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8080

# 3. Frontend (new terminal)
cd frontend
npm install
npm run dev                   # http://localhost:3000
```

Verify: `curl localhost:8080/health` → postgres/redis/chromadb all `ok`,
then sign up at `/register`, log in, land on `/dashboard`.

> Dev email is suppressed (`MAIL_SUPPRESS_SEND=true`): verification and reset
> tokens are printed in the backend logs instead of sent.

## Layout

```
backend/app/
  core/       config, security (JWT/Argon2), database, deps (tier gates)
  models/     all 13 DDD tables (MVP-wired + v1.5 forward-compat)
  schemas/    Pydantic request/response models
  api/v1/     auth + users routers
  services/   auth_service (rotation, reuse detection, reset, audit)
  utils/      mailer stub
frontend/src/
  lib/api.ts  typed client, in-memory access token, silent refresh
  app/        landing, login, register, dashboard shell
```

## Auth notes

- Refresh tokens are opaque; only SHA-256 hashes are stored. Rotation on every
  refresh; **reuse of a rotated token revokes all sessions** for that user.
- Password reset tokens expire in 30 minutes; a completed reset revokes all sessions.
- Tier (`free`/`pro`/`premium`) is enforced via the `require_tier` dependency —
  ready for the Stock Agent gateway limits.
- Deliberate deviation from the TDD: backend-issued JWT instead of NextAuth
  (single auth system; rotation/tier/audit live server-side per SRS FR-AUTH).
- MVP shell keeps the refresh token in `localStorage`; move to an httpOnly
  cookie before public launch.

## Engineering standards

Black + Ruff + MyPy (backend), ESLint + Prettier + strict TS (frontend),
GitHub Actions CI on push/PR. Branches: `main` + `feature/*`.
