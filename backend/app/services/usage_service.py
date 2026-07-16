"""Usage tracking and tier enforcement for stock analysis.

Tracks per-user, per-day usage. Enforces tier limits (Free: 5/day, Pro: 50/day, Premium: unlimited).
"""

from __future__ import annotations

from datetime import date
from typing import Any

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.billing import UsageLog
from app.models.user import User

logger = structlog.get_logger()

TIER_LIMITS: dict[str, int] = {
    "free": settings.tier_analysis_limit_free,
    "pro": settings.tier_analysis_limit_pro,
    "premium": settings.tier_analysis_limit_premium,
}

FEATURE_NAME = "stock_analysis"


class UsageLimitExceeded(Exception):
    def __init__(self, used: int, limit: int, tier: str):
        self.used = used
        self.limit = limit
        self.tier = tier
        super().__init__(
            f"Daily analysis limit reached ({used}/{limit}) for {tier} tier. "
            "Upgrade your plan for more analyses."
        )


async def get_usage_count(db: AsyncSession, user_id: str | Any, today: date | None = None) -> int:
    """Get the number of analyses used today by a user."""
    if today is None:
        from datetime import UTC, datetime

        today = datetime.now(UTC).date()

    result = await db.scalar(
        select(UsageLog.count).where(
            UsageLog.user_id == user_id,
            UsageLog.feature == FEATURE_NAME,
            UsageLog.usage_date == today,
        )
    )
    return result or 0


async def check_usage_limit(db: AsyncSession, user: User) -> int:
    """Check if user has remaining analyses. Returns remaining count.

    Raises UsageLimitExceeded if limit reached.
    """
    limit = TIER_LIMITS.get(user.tier.value, 0)
    if limit == -1:  # unlimited
        return -1

    used = await get_usage_count(db, user.id)
    remaining = max(0, limit - used)

    if remaining <= 0:
        raise UsageLimitExceeded(used=used, limit=limit, tier=user.tier.value)

    return remaining


async def record_usage(
    db: AsyncSession,
    user_id: str | Any,
    meta: dict | None = None,
    today: date | None = None,
) -> UsageLog:
    """Increment the usage counter for today."""
    if today is None:
        from datetime import UTC, datetime

        today = datetime.now(UTC).date()

    # Try to increment existing row
    existing = await db.scalar(
        select(UsageLog).where(
            UsageLog.user_id == user_id,
            UsageLog.feature == FEATURE_NAME,
            UsageLog.usage_date == today,
        )
    )

    if existing:
        existing.count += 1
        if meta:
            existing.meta = meta
        await db.flush()
        return existing

    # Create new row
    log = UsageLog(
        user_id=user_id,
        feature=FEATURE_NAME,
        usage_date=today,
        count=1,
        meta=meta,
    )
    db.add(log)
    await db.flush()
    return log


async def get_usage_info(db: AsyncSession, user: User) -> dict:
    """Get usage summary for the current user."""
    limit = TIER_LIMITS.get(user.tier.value, 0)
    used = await get_usage_count(db, user.id)

    if limit == -1:
        return {"used": used, "limit": -1, "remaining": -1, "tier": user.tier.value}

    return {
        "used": used,
        "limit": limit,
        "remaining": max(0, limit - used),
        "tier": user.tier.value,
    }
