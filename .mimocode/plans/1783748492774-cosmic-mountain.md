# Stock Analysis Agent — Full-Stack Implementation Plan

## Overview

Build the core product feature: an AI-powered Stock Analysis Agent that provides fundamental analysis, technical analysis, sentiment analysis, news summaries, and risk assessments. Full-stack: backend services + API + frontend dashboard.

**Tier limits**: Free 5/day, Pro 50/day, Premium unlimited
**Analysis types**: Fundamental, Technical, Sentiment, News Summary, Risk Assessment

---

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Frontend (Next.js)                     │
│  Stock Search → Analysis Dashboard → News Feed → Charts  │
└──────────────────────────┬──────────────────────────────┘
                           │ REST API
┌──────────────────────────▼──────────────────────────────┐
│                    FastAPI Backend                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐  │
│  │ Routes   │→ │ Services │→ │ MarketDataProvider   │  │
│  │ /analyze │  │ stock_   │  │  ├─ yfinance (dev)   │  │
│  │ /news    │  │ analysis │  │  └─ EOD API (prod)   │  │
│  │ /market  │  │ _service │  └──────────────────────┘  │
│  └──────────┘  └────┬─────┘                            │
│                     │                                   │
│  ┌──────────┐  ┌────▼─────┐  ┌──────────────────────┐  │
│  │ UsageLog │  │ LiteLLM  │  │ Cache Layer          │  │
│  │ tier     │  │ (DeepSeek│  │  ├─ DB (analysis)    │  │
│  │ gating   │  │  primary)│  │  └─ Redis (hot data) │  │
│  └──────────┘  └──────────┘  └──────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## Backend Implementation

### 1. Market Data Provider Abstraction

**File**: `backend/app/services/market_data.py` (NEW)

Abstract interface for fetching market data. Swappable per AGENTS.md rule.

```python
class MarketDataProvider(Protocol):
    async def get_quote(self, ticker: str) -> dict: ...
    async def get_history(self, ticker: str, period: str) -> list[dict]: ...
    async def get_financials(self, ticker: str) -> dict: ...
    async def search(self, query: str) -> list[dict]: ...
```

**Implementation**: `YFinanceProvider` (dev) wrapping yfinance via `httpx` (yfinance is sync — run in executor).

**Key decisions**:
- yfinance runs in `asyncio.to_thread()` to avoid blocking the event loop
- Rate limit: 2 req/sec for yfinance (unofficial API)
- Response normalization: all providers return the same dict schema
- Error handling: provider failures return structured errors, never crash the request

### 2. LLM Analysis Engine

**File**: `backend/app/services/llm_engine.py` (NEW)

LiteLLM integration for all AI analysis.

**Analysis prompts** (one per type):
- `FUNDAMENTAL`: Analyze financial metrics, valuation ratios, earnings, revenue growth
- `TECHNICAL`: Analyze price trends, moving averages, RSI, MACD, support/resistance
- `SENTIMENT`: Analyze news sentiment, social media, analyst ratings
- `NEWS_SUMMARY`: Summarize recent news, key events, market impact
- `RISK_ASSESSMENT`: Evaluate volatility, correlation, downside risk, Sharpe ratio

**Key decisions**:
- Use `litellm.acompletion()` for async LLM calls
- Primary: `deepseek/deepseek-chat`, Fallback: configurable
- Structured output: force JSON responses via prompt engineering
- Timeout: 30s per LLM call
- Cost tracking: log token usage per request
- Streaming: NOT for MVP — return complete analysis

### 3. Stock Analysis Service

**File**: `backend/app/services/stock_analysis_service.py` (NEW)

Orchestrates market data + LLM + caching + usage tracking.

**Flow**:
1. Check cache → return if fresh (TTL: 4h for fundamental, 1h for technical, 30min for news)
2. Check usage limit (tier gate)
3. Fetch market data from provider
4. Run LLM analysis
5. Cache result in `StockAnalysisCache`
6. Increment usage counter in `UsageLog`
7. Return analysis

**Caching strategy**:
- `StockAnalysisCache` table: long-lived cache for LLM outputs
- Redis: hot cache for market quotes (5min TTL)
- Stale-while-revalidate: return stale + refresh in background for premium users

### 4. News Ingestion Service

**File**: `backend/app/services/news_service.py` (NEW)

Fetches and processes news articles.

**Flow**:
1. Fetch news from yfinance (or news API)
2. Deduplicate by URL
3. Store in `NewsArticle` table
4. Generate embeddings via ChromaDB (for future RAG)
5. Run sentiment analysis via LLM
6. Return processed articles

### 5. Usage Tracking Service

**File**: `backend/app/services/usage_service.py` (NEW)

Tracks per-user, per-day usage for tier enforcement.

**Tier limits** (from `.env` or hardcoded):
```python
TIER_LIMITS = {
    "free": 5,
    "pro": 50,
    "premium": -1,  # unlimited
}
```

**Flow**:
1. Query `UsageLog` for today's count
2. If count >= limit → raise `UsageLimitExceeded`
3. Increment counter (INSERT or UPDATE)
4. Return remaining count

### 6. API Endpoints

**File**: `backend/app/api/v1/stock.py` (NEW)
**Schema**: `backend/app/schemas/stock.py` (NEW)

| Method | Path | Auth | Tier | Description |
|--------|------|------|------|-------------|
| POST | `/api/v1/stock/analyze` | Yes | Free | Run full analysis on a ticker |
| GET | `/api/v1/stock/analysis/{ticker}` | Yes | Free | Get cached analysis |
| GET | `/api/v1/stock/news/{ticker}` | Yes | Free | Get news for a ticker |
| GET | `/api/v1/stock/market/{ticker}` | Yes | Free | Get real-time quote |
| GET | `/api/v1/stock/search` | Yes | Free | Search tickers |
| GET | `/api/v1/stock/usage` | Yes | Free | Get today's usage count |

**Request/Response schemas**:
```python
# Request
class AnalyzeRequest(BaseModel):
    ticker: str = Field(max_length=10, pattern=r"^[A-Z]{1,5}$")
    analysis_types: list[AnalysisType] = [AnalysisType.FUNDAMENTAL]

# Response
class AnalysisResult(BaseModel):
    ticker: str
    analysis_type: AnalysisType
    payload: dict  # LLM output
    cached: bool
    created_at: datetime

class UsageInfo(BaseModel):
    used: int
    limit: int
    remaining: int
    tier: str
```

### 7. Config Updates

**File**: `backend/app/core/config.py` (MODIFY)

Add market data and LLM settings:
```python
# Market data
market_data_provider: str = "yfinance"
eod_api_key: str = ""

# LLM
litellm_primary_model: str = "deepseek/deepseek-chat"
litellm_fallback_model: str = ""
llm_timeout_seconds: int = 30

# Tier limits
tier_analysis_limit_free: int = 5
tier_analysis_limit_pro: int = 50
tier_analysis_limit_premium: int = -1  # unlimited

# Cache TTLs (seconds)
cache_ttl_fundamental: int = 14400  # 4h
cache_ttl_technical: int = 3600     # 1h
cache_ttl_sentiment: int = 1800     # 30min
cache_ttl_news: int = 900           # 15min
```

### 8. Dependencies

**File**: `backend/pyproject.toml` (MODIFY)

Add:
```
"yfinance>=0.2.40",
```

(litellm and chromadb-client already installed)

### 9. Router Registration

**File**: `backend/app/api/v1/router.py` (MODIFY)

Add stock router.

---

## Frontend Implementation

### 10. Install Chart Library

**File**: `frontend/package.json` (MODIFY)

Add: `recharts` for stock charts.

### 11. Stock Analysis API Client

**File**: `frontend/src/lib/api.ts` (MODIFY)

Add API functions:
```typescript
analyze(ticker: string, types: string[]): Promise<AnalysisResult[]>
getAnalysis(ticker: string): Promise<AnalysisResult[]>
getNews(ticker: string): Promise<NewsArticle[]>
getQuote(ticker: string): Promise<MarketQuote>
searchTickers(query: string): Promise<TickerSearchResult[]>
getUsage(): Promise<UsageInfo>
```

### 12. Dashboard Components

**Files**: `frontend/src/components/` (NEW)

| Component | Description |
|-----------|-------------|
| `StockSearch.tsx` | Autocomplete ticker search input |
| `AnalysisDashboard.tsx` | Main analysis display with tabs |
| `FundamentalAnalysis.tsx` | Financial metrics, valuation ratios |
| `TechnicalChart.tsx` | Price chart with overlays (recharts) |
| `SentimentCard.tsx` | Sentiment gauge + breakdown |
| `NewsFeed.tsx` | News article list with sentiment badges |
| `RiskMeter.tsx` | Risk assessment visualization |
| `UsageBar.tsx` | Daily usage remaining indicator |

### 13. Dashboard Page Update

**File**: `frontend/src/app/dashboard/page.tsx` (MODIFY)

Replace placeholder with real stock analysis UI:
- Stock search bar at top
- Analysis results below
- Sidebar nav items become clickable

---

## Implementation Order

### Phase 1: Backend Foundation (Days 1-2)
1. Add yfinance dependency
2. Create `MarketDataProvider` abstraction + `YFinanceProvider`
3. Add config settings for market data, LLM, tier limits, cache TTLs
4. Create `UsageService` with tier enforcement
5. Write tests for market data provider and usage service

### Phase 2: LLM Engine (Day 3)
6. Create `LLMEngine` with prompt templates for all 5 analysis types
7. Add structured JSON output parsing
8. Write tests for LLM engine (mock LiteLLM)

### Phase 3: Core Service (Days 3-4)
9. Create `StockAnalysisService` (orchestrator)
10. Implement caching logic (DB + Redis)
11. Create `NewsService` for news ingestion
12. Write integration tests

### Phase 4: API Layer (Day 5)
13. Create Pydantic schemas for stock endpoints
14. Create stock router with all 6 endpoints
15. Register router
16. Write API tests (using test client)

### Phase 5: Frontend (Days 6-8)
17. Install recharts
18. Add stock API functions to `api.ts`
19. Build `StockSearch` component
20. Build `AnalysisDashboard` with tabs
21. Build individual analysis components
22. Build `NewsFeed` component
23. Update dashboard page
24. Test end-to-end

### Phase 6: Polish + Testing (Day 9)
25. Error handling for all edge cases
26. Loading states and skeletons
27. Empty states
28. Rate limit error display
29. Final lint/type/test pass

---

## Critical Files to Create/Modify

### New Files
| File | Purpose |
|------|---------|
| `backend/app/services/market_data.py` | Market data provider abstraction + yfinance |
| `backend/app/services/llm_engine.py` | LiteLLM integration + prompts |
| `backend/app/services/stock_analysis_service.py` | Core orchestrator |
| `backend/app/services/news_service.py` | News ingestion |
| `backend/app/services/usage_service.py` | Tier enforcement |
| `backend/app/api/v1/stock.py` | Stock API endpoints |
| `backend/app/schemas/stock.py` | Pydantic schemas |
| `backend/tests/test_market_data.py` | Market data tests |
| `backend/tests/test_stock_analysis.py` | Stock analysis tests |
| `backend/tests/test_usage.py` | Usage service tests |
| `frontend/src/components/StockSearch.tsx` | Ticker search |
| `frontend/src/components/AnalysisDashboard.tsx` | Main dashboard |
| `frontend/src/components/FundamentalAnalysis.tsx` | Fundamental view |
| `frontend/src/components/TechnicalChart.tsx` | Price chart |
| `frontend/src/components/SentimentCard.tsx` | Sentiment view |
| `frontend/src/components/NewsFeed.tsx` | News list |
| `frontend/src/components/RiskMeter.tsx` | Risk visualization |
| `frontend/src/components/UsageBar.tsx` | Usage indicator |

### Modified Files
| File | Changes |
|------|---------|
| `backend/app/core/config.py` | Add market/LLM/tier/cache settings |
| `backend/app/api/v1/router.py` | Register stock router |
| `backend/pyproject.toml` | Add yfinance |
| `.env.example` | Add new env vars |
| `frontend/package.json` | Add recharts |
| `frontend/src/lib/api.ts` | Add stock API functions |
| `frontend/src/app/dashboard/page.tsx` | Replace placeholder with real UI |

---

## Drawbacks & Mitigations

### 1. yfinance Rate Limits
**Risk**: yfinance is unofficial, can rate-limit or break.
**Mitigation**: 
- Rate limit ourselves (2 req/sec)
- Cache aggressively (4h for fundamentals)
- Abstract provider interface → swap to EOD/Polygon at launch
- Fallback: return cached data if provider fails

### 2. LLM Latency
**Risk**: DeepSeek inference takes 5-15s per analysis.
**Mitigation**:
- Cache LLM outputs (avoid re-analysis)
- Run analysis types in parallel with `asyncio.gather()`
- Show progressive loading in frontend
- Background analysis for premium users

### 3. LLM Cost
**Risk**: Each analysis costs ~$0.01-0.05 in API calls.
**Mitigation**:
- Aggressive caching (most users see cached results)
- Tier limits control usage
- Track cost per user in UsageLog metadata
- Fallback to smaller model for simple analyses

### 4. Data Accuracy
**Risk**: LLM may hallucinate financial data.
**Mitigation**:
- LLM receives raw market data as context (not asked to recall)
- Structured output parsing validates response format
- Disclaimer: "AI-generated analysis, not financial advice"
- Market data from yfinance is source of truth, LLM interprets it

### 5. ChromaDB Embeddings
**Risk**: Embedding generation adds latency.
**Mitigation**:
- Embeddings are optional for MVP (skip if ChromaDB is down)
- News articles are useful without embeddings
- Embed in background, not on request path

### 6. Frontend Bundle Size
**Risk**: recharts adds ~200KB to bundle.
**Mitigation**:
- Dynamic import (`next/direct`) for chart components
- Only load charts when analysis tab is active
- Use lightweight alternatives if needed

---

## Verification

### Backend
1. `uv run ruff check . && uv run black --check . && uv run mypy app`
2. `uv run pytest -v` — all new + existing tests pass
3. Manual: `curl -H "Authorization: Bearer $TOKEN" localhost:8080/api/v1/stock/analyze -d '{"ticker":"AAPL"}'` → returns analysis
4. Manual: verify tier limits work (5 free analyses, then 403)
5. Manual: verify cache hits (second request for same ticker returns cached)

### Frontend
1. `npm run lint && npm run build`
2. Manual: search for "AAPL" → shows analysis
3. Manual: check usage bar decrements
4. Manual: verify charts render with data
5. Manual: verify news feed loads

### End-to-End
1. Start docker-compose (postgres + redis + chromadb)
2. Start backend (`uv run uvicorn app.main:app --reload`)
3. Start frontend (`npm run dev`)
4. Sign up → free tier → analyze AAPL → see results → usage decrements
5. Analyze 5 tickers → 6th attempt shows limit reached
