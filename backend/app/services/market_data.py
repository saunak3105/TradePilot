"""Market data provider abstraction.

Per AGENTS.md: keep abstractions swappable — yfinance for dev, EOD/Polygon at launch.
All providers return normalized dict schemas so downstream code is provider-agnostic.
"""

from __future__ import annotations

import asyncio
from typing import Any, Protocol

import httpx
import structlog
import yfinance as yf

logger = structlog.get_logger()


class MarketDataProvider(Protocol):
    async def get_quote(self, ticker: str) -> dict[str, Any]: ...
    async def get_history(
        self, ticker: str, period: str = "1mo", interval: str = "1d"
    ) -> list[dict[str, Any]]: ...
    async def get_financials(self, ticker: str) -> dict[str, Any]: ...
    async def search(self, query: str) -> list[dict[str, Any]]: ...


class YFinanceProvider:
    """yfinance-based market data provider (dev/testing)."""

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(timeout=10)

    async def get_quote(self, ticker: str) -> dict[str, Any]:
        try:
            t = await asyncio.to_thread(yf.Ticker, ticker)
            info = await asyncio.to_thread(lambda: t.info)
            return {
                "ticker": ticker.upper(),
                "name": info.get("shortName") or info.get("longName", ticker),
                "price": info.get("currentPrice") or info.get("regularMarketPrice"),
                "change": info.get("regularMarketChange"),
                "change_percent": info.get("regularMarketChangePercent"),
                "volume": info.get("volume"),
                "market_cap": info.get("marketCap"),
                "pe_ratio": info.get("trailingPE"),
                "52w_high": info.get("fiftyTwoWeekHigh"),
                "52w_low": info.get("fiftyTwoWeekLow"),
                "currency": info.get("currency", "USD"),
                "exchange": info.get("exchange", ""),
            }
        except Exception:
            logger.warning("yfinance_quote_failed", ticker=ticker)
            return {"ticker": ticker.upper(), "error": "Failed to fetch quote"}

    async def get_history(
        self, ticker: str, period: str = "1mo", interval: str = "1d"
    ) -> list[dict[str, Any]]:
        try:
            t = await asyncio.to_thread(yf.Ticker, ticker)
            df = await asyncio.to_thread(lambda: t.history(period=period, interval=interval))
            if df.empty:
                return []
            records: list[dict[str, Any]] = []
            for idx, row in df.iterrows():
                records.append(
                    {
                        "date": idx.strftime("%Y-%m-%d"),
                        "open": round(float(row.get("Open", 0)), 2),
                        "high": round(float(row.get("High", 0)), 2),
                        "low": round(float(row.get("Low", 0)), 2),
                        "close": round(float(row.get("Close", 0)), 2),
                        "volume": int(row.get("Volume", 0)),
                    }
                )
            return records
        except Exception:
            logger.warning("yfinance_history_failed", ticker=ticker)
            return []

    async def get_financials(self, ticker: str) -> dict[str, Any]:
        try:
            t = await asyncio.to_thread(yf.Ticker, ticker)
            info = await asyncio.to_thread(lambda: t.info)
            return {
                "ticker": ticker.upper(),
                "revenue": info.get("totalRevenue"),
                "net_income": info.get("netIncomeToCommon"),
                "profit_margin": info.get("profitMargins"),
                "operating_margin": info.get("operatingMargins"),
                "roe": info.get("returnOnEquity"),
                "debt_to_equity": info.get("debtToEquity"),
                "current_ratio": info.get("currentRatio"),
                "book_value": info.get("bookValue"),
                "price_to_book": info.get("priceToBook"),
                "earnings_per_share": info.get("trailingEps"),
                "dividend_yield": info.get("dividendYield"),
                "revenue_growth": info.get("revenueGrowth"),
                "earnings_growth": info.get("earningsGrowth"),
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "employee_count": info.get("fullTimeEmployees"),
            }
        except Exception:
            logger.warning("yfinance_financials_failed", ticker=ticker)
            return {"ticker": ticker.upper(), "error": "Failed to fetch financials"}

    async def search(self, query: str) -> list[dict[str, Any]]:
        try:
            results = await asyncio.to_thread(
                lambda: yf.search(query) if hasattr(yf, "search") else {"quotes": []}
            )
            quotes = results.get("quotes", [])[:10]
            return [
                {
                    "ticker": q.get("symbol", ""),
                    "name": q.get("shortname") or q.get("longname", ""),
                    "exchange": q.get("exchange", ""),
                    "type": q.get("quoteType", ""),
                }
                for q in quotes
                if q.get("symbol")
            ]
        except Exception:
            logger.warning("yfinance_search_failed", query=query)
            return []


def get_market_data_provider() -> MarketDataProvider:
    """Factory: returns the configured market data provider."""
    from app.core.config import settings

    if settings.market_data_provider == "yfinance":
        return YFinanceProvider()
    # Future: EODProvider, PolygonProvider, etc.
    return YFinanceProvider()
