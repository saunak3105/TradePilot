"""All 13 DDD tables. Import everything so Alembic autogenerate sees the full metadata.

MVP-wired: users, refresh_tokens, verification_tokens, subscriptions, usage_logs,
           audit_logs, stock_analysis_cache, news_articles
v1.5 (created, not wired): portfolios, holdings, trades, learning_documents,
           user_preferences
"""

from app.models.audit import AuditLog
from app.models.auth import RefreshToken, VerificationToken
from app.models.billing import Subscription, UsageLog
from app.models.learning import LearningDocument
from app.models.market import NewsArticle, StockAnalysisCache
from app.models.portfolio import Holding, Portfolio, Trade
from app.models.preferences import UserPreferences
from app.models.user import User, UserRole, UserTier

__all__ = [
    "User",
    "UserRole",
    "UserTier",
    "RefreshToken",
    "VerificationToken",
    "Subscription",
    "UsageLog",
    "AuditLog",
    "StockAnalysisCache",
    "NewsArticle",
    "Portfolio",
    "Holding",
    "Trade",
    "LearningDocument",
    "UserPreferences",
]
