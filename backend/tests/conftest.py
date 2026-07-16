import os
from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

os.environ.setdefault("JWT_SECRET", "test-secret-for-ci-only-not-for-production")
os.environ.setdefault("MAIL_SUPPRESS_SEND", "true")

from app.core.database import Base  # noqa: E402
from app.main import app  # noqa: E402

# In-memory SQLite for tests — adapt JSONB to JSON for SQLite compatibility
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"
test_engine = create_async_engine(TEST_DB_URL, echo=False)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@event.listens_for(test_engine.sync_engine, "before_cursor_execute")
def _adapt_jsonb(conn, cursor, statement, parameters, context, executemany):
    """Replace JSONB with JSON for SQLite compatibility."""
    pass  # Handled by column type adaptation below


# Monkey-patch JSONB to JSON for SQLite test environment
from sqlalchemy.dialects.postgresql import JSONB  # noqa: E402

_orig_compile = JSONB._compiler_dispatch if hasattr(JSONB, "_compiler_dispatch") else None

# Use a simpler approach: register a visit_JSONB that delegates to visit_JSON
from sqlalchemy.ext.compiler import compiles  # noqa: E402


@compiles(JSONB, "sqlite")
def compile_jsonb_sqlite(type_, compiler, **kw):
    return "JSON"


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with TestSessionLocal() as session:
        yield session
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
