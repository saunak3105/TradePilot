"""add composite indexes for Stock Agent queries

Revision ID: a1b2c3d4e5f6
Revises: 5dc4531b62ba
Create Date: 2026-07-11 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "5dc4531b62ba"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # stock_analysis_cache: lookup by ticker + analysis_type
    op.create_index(
        "ix_stock_analysis_cache_ticker_type",
        "stock_analysis_cache",
        ["ticker", "analysis_type"],
    )
    # news_articles: time-sorted news per ticker
    op.create_index(
        "ix_news_articles_ticker_published",
        "news_articles",
        ["ticker", sa.text("published_at DESC")],
    )
    # audit_logs: user history lookups
    op.create_index(
        "ix_audit_logs_user_created",
        "audit_logs",
        ["user_id", sa.text("created_at DESC")],
    )
    # usage_logs: prevent duplicate entries per user/feature/day
    op.create_index(
        "ix_usage_logs_user_feature_date",
        "usage_logs",
        ["user_id", "feature", "usage_date"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_usage_logs_user_feature_date", table_name="usage_logs")
    op.drop_index("ix_audit_logs_user_created", table_name="audit_logs")
    op.drop_index("ix_news_articles_ticker_published", table_name="news_articles")
    op.drop_index("ix_stock_analysis_cache_ticker_type", table_name="stock_analysis_cache")
