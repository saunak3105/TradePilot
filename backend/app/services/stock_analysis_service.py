"""Stock Analysis Service — core orchestrator.

Coordinates market data fetching, LLM analysis, caching, and usage tracking.
This is the main entry point for all stock analysis operations.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.market import StockAnalysisCache
from app.models.user import User
from app.services.llm_engine import AnalysisType, run_analysis
from app.services.market_data import MarketDataProvider, get_market_data_provider
from app.services.usage_service import check_usage_limit, record_usage

logger = structlog.get_logger()

# Cache TTL mapping
CACHE_TTL: dict[AnalysisType, int] = {
    AnalysisType.FUNDAMENTAL: settings.cache_ttl_fundamental,
    AnalysisType.TECHNICAL: settings.cache_ttl_technical,
    AnalysisType.SENTIMENT: settings.cache_ttl_sentiment,
    AnalysisType.NEWS_SUMMARY: settings.cache_ttl_news,
    AnalysisType.RISK_ASSESSMENT: settings.cache_ttl_fundamental,
}


async def _get_cached(
    db: AsyncSession, ticker: str, analysis_type: AnalysisType
) -> dict[str, Any] | None:
    """Check cache for a fresh analysis result."""
    result = await db.scalar(
        select(StockAnalysisCache).where(
            StockAnalysisCache.ticker == ticker.upper(),
            StockAnalysisCache.analysis_type == analysis_type.value,
            StockAnalysisCache.expires_at > datetime.now(UTC),
        )
    )
    if result:
        return result.payload
    return None


async def _store_cache(
    db: AsyncSession,
    ticker: str,
    analysis_type: AnalysisType,
    payload: dict[str, Any],
) -> None:
    """Store analysis result in cache."""
    ttl = CACHE_TTL.get(analysis_type, 3600)
    cache_entry = StockAnalysisCache(
        ticker=ticker.upper(),
        analysis_type=analysis_type.value,
        payload=payload,
        expires_at=datetime.now(UTC) + timedelta(seconds=ttl),
    )
    db.add(cache_entry)
    await db.flush()


async def _build_context(
    provider: MarketDataProvider,
    ticker: str,
    analysis_type: AnalysisType,
    existing_news: list[dict] | None = None,
) -> dict[str, Any]:
    """Build the context dict for LLM prompts based on analysis type."""
    context: dict[str, Any] = {}

    if analysis_type in (AnalysisType.FUNDAMENTAL, AnalysisType.RISK_ASSESSMENT):
        quote = await provider.get_quote(ticker)
        financials = await provider.get_financials(ticker)
        context["price"] = quote.get("price", "N/A")
        context["market_cap"] = quote.get("market_cap", "N/A")
        context["financial_data"] = _format_dict(financials)
        context["market_data"] = _format_dict(quote)

    elif analysis_type == AnalysisType.TECHNICAL:
        quote = await provider.get_quote(ticker)
        history = await provider.get_history(ticker, period="1mo", interval="1d")
        context["price"] = quote.get("price", "N/A")
        context["price_data"] = _format_history(history)

    elif analysis_type in (AnalysisType.SENTIMENT, AnalysisType.NEWS_SUMMARY):
        quote = await provider.get_quote(ticker)
        context["price"] = quote.get("price", "N/A")
        if existing_news:
            context["news_data"] = _format_news(existing_news)
        else:
            context["news_data"] = "No recent news available."
        context["market_context"] = _format_dict(quote)

    return context


def _format_dict(d: dict) -> str:
    return "\n".join(f"- {k}: {v}" for k, v in d.items() if v is not None)


def _format_history(history: list[dict]) -> str:
    if not history:
        return "No price history available."
    lines = ["Date | Open | High | Low | Close | Volume"]
    for h in history[-30:]:
        lines.append(
            f"{h['date']} | {h['open']} | {h['high']} | {h['low']} | {h['close']} | {h['volume']}"
        )
    return "\n".join(lines)


def _format_news(news: list[dict]) -> str:
    if not news:
        return "No recent news available."
    lines = []
    for n in news[:10]:
        sentiment = n.get("sentiment", "neutral")
        lines.append(f"[{sentiment.upper()}] {n.get('title', 'No title')}")
        if n.get("summary"):
            lines.append(f"  {n['summary'][:200]}")
    return "\n".join(lines)


async def analyze_stock(
    db: AsyncSession,
    user: User,
    ticker: str,
    analysis_types: list[AnalysisType] | None = None,
) -> list[dict[str, Any]]:
    """Run stock analysis for a user.

      1. Check cache for each requested type
    2. Check usage limit
      3. Fetch market data + run LLM for uncached types
      4. Cache results + record usage
      5. Return all results

      Raises UsageLimitExceeded if user has no remaining analyses.
    """
    ticker = ticker.upper().strip()
    if analysis_types is None:
        analysis_types = [
            AnalysisType.FUNDAMENTAL,
            AnalysisType.TECHNICAL,
            AnalysisType.SENTIMENT,
            AnalysisType.NEWS_SUMMARY,
            AnalysisType.RISK_ASSESSMENT,
        ]

    provider = get_market_data_provider()
    results: list[dict[str, Any]] = []

    # Step 1: Check cache for all types
    uncached_types: list[AnalysisType] = []
    for at in analysis_types:
        cached = await _get_cached(db, ticker, at)
        if cached:
            results.append(
                {
                    "ticker": ticker,
                    "analysis_type": at.value,
                    "payload": cached,
                    "cached": True,
                    "created_at": datetime.now(UTC).isoformat(),
                }
            )
        else:
            uncached_types.append(at)

    # If everything was cached, return early
    if not uncached_types:
        return results

    # Step 2: Check usage limit (only for uncached)
    await check_usage_limit(db, user)

    # Step 3: Fetch market data + run LLM for uncached types
    # Run in parallel for speed
    async def _run_one(at: AnalysisType) -> dict[str, Any]:
        context = await _build_context(provider, ticker, at)
        payload = await run_analysis(at, ticker, context)
        await _store_cache(db, ticker, at, payload)
        return {
            "ticker": ticker,
            "analysis_type": at.value,
            "payload": payload,
            "cached": False,
            "created_at": datetime.now(UTC).isoformat(),
        }

    new_results = await asyncio.gather(
        *[_run_one(at) for at in uncached_types],
        return_exceptions=True,
    )

    for r in new_results:
        if isinstance(r, BaseException):
            logger.error("analysis_failed", ticker=ticker, error=str(r))
            continue
        results.append(r)

    # Step 4: Record usage (one count per request, not per analysis type)
    meta = {"ticker": ticker, "types": [t.value for t in uncached_types]}
    await record_usage(db, user.id, meta=meta)

    return results


async def get_cached_analysis(
    db: AsyncSession, ticker: str, analysis_type: AnalysisType
) -> dict[str, Any] | None:
    """Get a cached analysis result (if fresh)."""
    return await _get_cached(db, ticker.upper(), analysis_type)


async def get_stock_quote(provider: MarketDataProvider | None, ticker: str) -> dict[str, Any]:
    """Get a real-time stock quote."""
    if provider is None:
        provider = get_market_data_provider()
    return await provider.get_quote(ticker.upper())


async def search_tickers(provider: MarketDataProvider | None, query: str) -> list[dict[str, Any]]:
    """Search for tickers matching a query."""
    if provider is None:
        provider = get_market_data_provider()
    return await provider.search(query)
