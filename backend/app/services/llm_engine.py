"""LLM analysis engine using LiteLLM (DeepSeek primary, configurable fallback).

Provides structured stock analysis across 5 types:
- Fundamental: financial metrics, valuation, earnings
- Technical: price trends, indicators, support/resistance
- Sentiment: news sentiment, social media, analyst ratings
- News Summary: recent news events, market impact
- Risk Assessment: volatility, correlation, downside risk

All prompts enforce structured JSON output for reliable parsing.
"""

from __future__ import annotations

import json
from enum import StrEnum
from typing import Any

import litellm
import structlog

from app.core.config import settings

logger = structlog.get_logger()

# Suppress litellm's noisy logging
litellm.suppress_debug_info = True


class AnalysisType(StrEnum):
    FUNDAMENTAL = "fundamental"
    TECHNICAL = "technical"
    SENTIMENT = "sentiment"
    NEWS_SUMMARY = "news_summary"
    RISK_ASSESSMENT = "risk_assessment"


ANALYSIS_PROMPTS: dict[AnalysisType, str] = {
    AnalysisType.FUNDAMENTAL: """You are a senior equity analyst. Analyze the following stock data.

Stock: {ticker}
Current Price: ${price}
Market Cap: {market_cap}

Financial Data:
{financial_data}

Provide your analysis as a JSON object with these exact fields:
{{
  "summary": "2-3 sentence overall assessment",
  "valuation": "undervalued/fairly valued/overvalued with reasoning",
  "financial_health": "strong/moderate/weak with key metrics",
  "earnings_outlook": "positive/neutral/negative with reasoning",
  "key_metrics": {{
    "pe_ratio": "analysis of P/E",
    "profit_margin": "analysis of margins",
    "debt_level": "analysis of debt",
    "growth": "analysis of growth trends"
  }},
  "recommendation": "buy/hold/sell with brief reasoning",
  "confidence": "high/medium/low"
}}

Be data-driven. Base analysis on the provided numbers, not general knowledge.""",
    AnalysisType.TECHNICAL: """You are a technical analyst. Analyze the following price data.

Stock: {ticker}
Current Price: ${price}

Price History (last 30 days):
{price_data}

Provide your analysis as a JSON object with these exact fields:
{{
  "summary": "2-3 sentence technical outlook",
  "trend": "bullish/bearish/sideways",
  "support_levels": ["price1", "price2"],
  "resistance_levels": ["price1", "price2"],
  "indicators": {{
    "rsi": "overbought/oversold/neutral with value",
    "moving_averages": "above/below key MAs",
    "momentum": "strong/weak/neutral"
  }},
  "pattern": "any notable chart pattern or 'none'",
  "recommendation": "buy/hold/sell based on technicals",
  "confidence": "high/medium/low"
}}

Analyze trends, momentum, and key price levels.""",
    AnalysisType.SENTIMENT: """You are a sentiment analyst. Analyze the news and market data.

Stock: {ticker}
Recent News:
{news_data}

Market Context:
{market_context}

Provide your analysis as a JSON object with these exact fields:
{{
  "summary": "2-3 sentence sentiment overview",
  "overall_sentiment": "very_positive/positive/neutral/negative/very_negative",
  "sentiment_score": 0.0 to 1.0,
  "news_sentiment": "positive/neutral/negative based on headlines",
  "analyst_consensus": "bullish/bearish/mixed if available",
  "key_themes": ["theme1", "theme2"],
  "risks": ["risk1", "risk2"],
  "catalysts": ["catalyst1", "catalyst2"]
}}

Score sentiment numerically: 0.0 = extremely negative, 0.5 = neutral, 1.0 = extremely positive.""",
    AnalysisType.NEWS_SUMMARY: """You are a financial news editor. Summarize the recent news.

Stock: {ticker}
Recent News Articles:
{news_data}

Provide your analysis as a JSON object with these exact fields:
{{
  "summary": "3-4 sentence executive summary of recent news",
  "headlines": [
    {{
      "title": "headline text",
      "sentiment": "positive/negative/neutral",
      "impact": "high/medium/low"
    }}
  ],
  "key_events": ["event1", "event2"],
  "market_impact": "how this news affects the stock",
  "outlook": "what to watch going forward"
}}

Focus on material news that affects the stock's value.""",
    AnalysisType.RISK_ASSESSMENT: """You are a risk analyst. Assess the investment risk.

Stock: {ticker}
Current Price: ${price}
Market Data:
{market_data}

Financial Data:
{financial_data}

Provide your analysis as a JSON object with these exact fields:
{{
  "summary": "2-3 sentence risk overview",
  "overall_risk": "low/moderate/high/very_high",
  "risk_score": 0.0 to 1.0,
  "volatility": "low/moderate/high with context",
  "downside_risk": "potential最大drawdown estimate",
  "key_risks": [
    {{"risk": "description", "severity": "high/medium/low", "likelihood": "high/medium/low"}}
  ],
  "mitigants": ["factor1", "factor2"],
  "risk_reward": "favorable/neutral/unfavorable"
}}

Score risk numerically: 0.0 = very low risk, 1.0 = very high risk.""",
}


async def run_analysis(
    analysis_type: AnalysisType,
    ticker: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    """Run an LLM analysis of the given type for a ticker.

    Args:
        analysis_type: Which analysis to perform
        ticker: Stock ticker symbol
        context: Data to include in the prompt (price, financials, news, etc.)

    Returns:
        Parsed JSON analysis result
    """
    prompt_template = ANALYSIS_PROMPTS[analysis_type]
    prompt = prompt_template.format(ticker=ticker, **context)

    model = settings.litellm_primary_model or "deepseek/deepseek-chat"

    try:
        response = await litellm.acompletion(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=2000,
            timeout=settings.llm_timeout_seconds,
        )

        content = response.choices[0].message.content or "{}"

        # Extract JSON from response (handle markdown code blocks)
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0]
        elif "```" in content:
            content = content.split("```")[1].split("```")[0]

        result = json.loads(content.strip())
        result["_model"] = model
        result["_tokens"] = {
            "prompt": response.usage.prompt_tokens if response.usage else 0,
            "completion": response.usage.completion_tokens if response.usage else 0,
        }
        return result

    except json.JSONDecodeError as e:
        logger.warning("llm_json_parse_failed", ticker=ticker, type=analysis_type, error=str(e))
        return {
            "summary": "Analysis completed but response format was unexpected.",
            "raw_response": content[:500] if "content" in dir() else "",
            "error": "parse_error",
        }
    except Exception as e:
        logger.error("llm_analysis_failed", ticker=ticker, type=analysis_type, error=str(e))

        # Try fallback model if configured
        if settings.litellm_fallback_model and model != settings.litellm_fallback_model:
            try:
                response = await litellm.acompletion(
                    model=settings.litellm_fallback_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=2000,
                    timeout=settings.llm_timeout_seconds,
                )
                content = response.choices[0].message.content or "{}"
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0]
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0]
                result = json.loads(content.strip())
                result["_model"] = settings.litellm_fallback_model
                return result
            except Exception:
                logger.error("llm_fallback_failed", ticker=ticker)

        return {
            "summary": "Analysis temporarily unavailable. Please try again later.",
            "error": "llm_unavailable",
        }
