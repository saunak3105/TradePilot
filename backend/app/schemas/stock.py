"""Pydantic schemas for stock analysis endpoints."""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.services.llm_engine import AnalysisType


class AnalyzeRequest(BaseModel):
    ticker: str = Field(max_length=10, pattern=r"^[A-Za-z]{1,5}$")
    analysis_types: list[AnalysisType] = Field(
        default=[
            AnalysisType.FUNDAMENTAL,
            AnalysisType.TECHNICAL,
            AnalysisType.SENTIMENT,
            AnalysisType.NEWS_SUMMARY,
            AnalysisType.RISK_ASSESSMENT,
        ],
        description="Types of analysis to run",
    )


class AnalysisResult(BaseModel):
    ticker: str
    analysis_type: str
    payload: dict
    cached: bool
    created_at: str


class MarketQuote(BaseModel):
    ticker: str
    name: str | None = None
    price: float | None = None
    change: float | None = None
    change_percent: float | None = None
    volume: int | None = None
    market_cap: int | None = None
    pe_ratio: float | None = None
    high_52w: float | None = Field(None, alias="52w_high")
    low_52w: float | None = Field(None, alias="52w_low")
    currency: str = "USD"
    exchange: str = ""


class TickerSearchResult(BaseModel):
    ticker: str
    name: str
    exchange: str = ""
    type: str = ""


class NewsArticleOut(BaseModel):
    id: str
    ticker: str | None
    title: str
    url: str
    source: str | None
    published_at: str | None
    summary: str | None
    sentiment: str | None


class UsageInfo(BaseModel):
    used: int
    limit: int
    remaining: int
    tier: str


class AnalysisResponse(BaseModel):
    results: list[AnalysisResult]
    usage: UsageInfo
