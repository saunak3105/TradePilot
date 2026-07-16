"""News ingestion service.

Fetches news articles for tickers, stores in DB, optionally generates embeddings.
For MVP: fetches from yfinance, stores in news_articles table.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

import structlog
import yfinance as yf
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.market import NewsArticle

logger = structlog.get_logger()


async def fetch_news_for_ticker(
    db: AsyncSession, ticker: str, limit: int = 20
) -> list[dict[str, Any]]:
    """Fetch and store news articles for a ticker.

    Returns the most recent articles (from DB after ingestion).
    """
    ticker = ticker.upper().strip()

    # Fetch from yfinance
    try:
        t = await asyncio.to_thread(yf.Ticker, ticker)
        raw_news = await asyncio.to_thread(lambda: t.news)
    except Exception:
        logger.warning("yfinance_news_failed", ticker=ticker)
        raw_news = []

    if not raw_news:
        raw_news = []

    # Normalize and store
    stored: list[dict[str, Any]] = []
    for item in raw_news[:limit]:
        url = item.get("link") or item.get("url", "")
        title = item.get("title", "")
        if not url or not title:
            continue

        # Deduplicate by URL
        existing = await db.scalar(select(NewsArticle).where(NewsArticle.url == url))
        if existing:
            stored.append(_article_to_dict(existing))
            continue

        # Parse published date
        pub_date = None
        if item.get("providerPublishTime"):
            try:
                pub_date = datetime.fromtimestamp(item["providerPublishTime"], tz=UTC)
            except (ValueError, OSError):
                pass

        article = NewsArticle(
            ticker=ticker,
            title=title[:512],
            url=url[:2048],
            source=item.get("publisher", ""),
            published_at=pub_date,
            summary=item.get("summary", ""),
        )
        db.add(article)
        await db.flush()
        stored.append(_article_to_dict(article))

    # Also fetch from DB (includes previously stored articles)
    db_articles = await db.scalars(
        select(NewsArticle)
        .where(NewsArticle.ticker == ticker)
        .order_by(NewsArticle.published_at.desc())
        .limit(limit)
    )

    return [_article_to_dict(a) for a in db_articles]


def _article_to_dict(article: NewsArticle) -> dict[str, Any]:
    return {
        "id": str(article.id),
        "ticker": article.ticker,
        "title": article.title,
        "url": article.url,
        "source": article.source,
        "published_at": article.published_at.isoformat() if article.published_at else None,
        "summary": article.summary,
        "sentiment": article.sentiment,
    }
