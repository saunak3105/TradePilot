"""Stock analysis API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from app.core.deps import DB, CurrentUser
from app.core.rate_limit import limiter
from app.schemas.stock import (
    AnalysisResponse,
    AnalysisResult,
    AnalyzeRequest,
    MarketQuote,
    NewsArticleOut,
    TickerSearchResult,
    UsageInfo,
)
from app.services import stock_analysis_service
from app.services.llm_engine import AnalysisType
from app.services.market_data import get_market_data_provider
from app.services.news_service import fetch_news_for_ticker
from app.services.usage_service import UsageLimitExceeded, get_usage_info

router = APIRouter(prefix="/stock", tags=["stock"])


@router.post("/analyze", response_model=AnalysisResponse)
@limiter.limit("30/minute")
async def analyze(
    request: Request,
    body: AnalyzeRequest,
    db: DB,
    user: CurrentUser,
):
    """Run AI-powered stock analysis for a ticker."""
    try:
        results = await stock_analysis_service.analyze_stock(
            db, user, body.ticker, body.analysis_types
        )
    except UsageLimitExceeded as e:
        raise HTTPException(status_code=429, detail=str(e)) from e

    usage = await get_usage_info(db, user)
    return AnalysisResponse(
        results=[AnalysisResult(**r) for r in results],
        usage=UsageInfo(**usage),
    )


@router.get("/analysis/{ticker}", response_model=list[AnalysisResult])
async def get_analysis(
    ticker: str,
    db: DB,
    user: CurrentUser,
):
    """Get cached analysis for a ticker."""
    results = []
    for at in AnalysisType:
        cached = await stock_analysis_service.get_cached_analysis(db, ticker, at)
        if cached:
            results.append(
                AnalysisResult(
                    ticker=ticker.upper(),
                    analysis_type=at.value,
                    payload=cached,
                    cached=True,
                    created_at="",
                )
            )
    return results


@router.get("/news/{ticker}", response_model=list[NewsArticleOut])
@limiter.limit("20/minute")
async def get_news(
    request: Request,
    ticker: str,
    db: DB,
    user: CurrentUser,
):
    """Get recent news for a ticker."""
    articles = await fetch_news_for_ticker(db, ticker)
    return [NewsArticleOut(**a) for a in articles]


@router.get("/market/{ticker}", response_model=MarketQuote)
@limiter.limit("30/minute")
async def get_quote(
    request: Request,
    ticker: str,
    user: CurrentUser,
):
    """Get real-time market quote for a ticker."""
    provider = get_market_data_provider()
    quote = await stock_analysis_service.get_stock_quote(provider, ticker)
    if quote.get("error"):
        raise HTTPException(status_code=404, detail=quote["error"])
    return MarketQuote(**quote)


@router.get("/search", response_model=list[TickerSearchResult])
@limiter.limit("20/minute")
async def search_tickers(
    request: Request,
    q: str,
    user: CurrentUser,
):
    """Search for tickers matching a query."""
    if len(q) < 1:
        return []
    provider = get_market_data_provider()
    results = await stock_analysis_service.search_tickers(provider, q)
    return [TickerSearchResult(**r) for r in results]


@router.get("/usage", response_model=UsageInfo)
async def get_usage(
    db: DB,
    user: CurrentUser,
):
    """Get today's analysis usage for the current user."""
    info = await get_usage_info(db, user)
    return UsageInfo(**info)
