"""TradePilot AI — FastAPI entrypoint."""

from contextlib import asynccontextmanager

import httpx
import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sqlalchemy import text
from starlette.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import engine

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ]
)
logger = structlog.get_logger()

limiter = Limiter(key_func=get_remote_address)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.redis = Redis.from_url(
        settings.redis_url,
        decode_responses=True,
        socket_connect_timeout=1,
        socket_timeout=1,
    )
    logger.info("startup", app=settings.app_name)
    yield
    await app.state.redis.aclose(close_connection_pool=True)
    await engine.dispose()
    logger.info("shutdown")


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(
    RateLimitExceeded,
    lambda _req, _exc: JSONResponse(status_code=429, content={"detail": "Too many requests"}),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health")
async def health():
    """Liveness + reachability of Postgres, Redis, Chroma (Step 8 exit criteria)."""
    status: dict[str, str] = {"app": "ok"}

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        status["postgres"] = "ok"
    except Exception:  # noqa: BLE001
        status["postgres"] = "error"

    try:
        await app.state.redis.ping()
        status["redis"] = "ok"
    except Exception:  # noqa: BLE001
        status["redis"] = "error"

    try:
        async with httpx.AsyncClient(timeout=3) as client:
            r = await client.get(f"{settings.chroma_url}/api/v2/heartbeat")
        status["chromadb"] = "ok" if r.status_code == 200 else "error"
    except Exception:  # noqa: BLE001
        status["chromadb"] = "error"

    return status
