# TradePilot AI

### Intelligent Trading Copilot

**AI-powered trading analysis, news intelligence, risk tooling, and trading education — in one platform.**

> ⚠️ **Analytical & educational only.** TradePilot AI is NOT a Registered Investment Advisor. It does not execute trades, guarantee returns, or provide personalized financial advice. Every analytical output carries a disclaimer.

---

## What is TradePilot?

TradePilot AI is a multi-agent SaaS that gives retail traders institutional-quality tooling:

- **Stock Analysis Agent** — indicators (RSI, MACD, EMA, SMA, ATR, Bollinger), trend detection, support/resistance, plain-English reasoning
- **News Intelligence Agent** — summarization, sentiment, event detection
- **Risk Agent** — deterministic position sizing, max-loss, risk/reward (no LLM in the math)
- **Orchestrator** — intent routing, multi-agent flows, graceful degradation

### MVP scope

Auth · Stock Analysis · Risk · News · Orchestrator · Billing

Deferred to v1.5: Portfolio, Trading Journal, Learning Agent, Admin Panel.

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15, TypeScript, Tailwind, ShadCN UI |
| Backend | FastAPI, Python 3.12, Pydantic, SQLAlchemy 2.0 (async) |
| Database | PostgreSQL 16 |
| Vector Store | ChromaDB (behind a `VectorStore` abstraction; Qdrant swap planned for Phase 2) |
| Cache / Queue | Redis 7 |
| Agent Runtime | LangGraph |
| LLM Gateway | LiteLLM (DeepSeek primary, fallback routing) |
| Market Data | yfinance (dev) → EOD Historical Data / Polygon (prod, pre-launch) |
| Billing | Stripe |
| Deploy | Railway (MVP) → AWS (scale) |

---

## Project Structure

```
TradePilot/
├── backend/              # FastAPI app
│   └── app/
│       ├── api/v1/       # Versioned routers
│       ├── core/         # Config, security, database
│       ├── models/       # SQLAlchemy models
│       ├── schemas/      # Pydantic schemas
│       ├── services/     # Business logic
│       └── utils/
├── frontend/             # Next.js app
├── docker-compose.yml    # Local dev infra
└── docs/
```

---

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (managed via `uv`)
- Node.js 20+

### 1. Infrastructure
```bash
cp .env.example .env          # fill in secrets
docker compose up -d          # Postgres + Redis + ChromaDB
```

### 2. Backend
```bash
cd backend
uv sync                       # install deps (provisions Python 3.12)
alembic upgrade head          # run migrations
uv run uvicorn app.main:app --reload
```

### 3. Frontend (new terminal)
```bash
cd frontend
npm install
npm run dev
```

### 4. Access
| Service | URL |
|---------|-----|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| API Docs (Swagger) | http://localhost:8000/docs |
| ChromaDB | http://localhost:8001 |

---

## Engineering Standards

- **Python:** Black, Ruff, MyPy, Pytest (≥70% coverage target)
- **TypeScript:** ESLint, Prettier, strict mode
- **Git:** `main` ← `feature/*` branches
- **CI:** GitHub Actions — lint + test on every PR

---

## License

MIT — see [LICENSE](LICENSE).
