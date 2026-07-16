"""TradePilot AI — FastAPI entrypoint."""

from contextlib import asynccontextmanager
from typing import Any

import httpx
import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import Redis
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import engine
from app.core.rate_limit import limiter
from app.services.auth_service import AuthError

structlog.configure(
    processors=[
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.JSONRenderer(),
    ]
)
logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------


async def _auth_error_handler(_request: Request, exc: Any) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


async def _rate_limit_handler(_request: Request, _exc: Any) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": "Too many requests"})


# ---------------------------------------------------------------------------
# Security headers middleware
# ---------------------------------------------------------------------------


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        return response


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.state.limiter = limiter

app.add_exception_handler(AuthError, _auth_error_handler)
app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health")
async def health():
    """Liveness + reachability of Postgres, Redis, Chroma."""
    status: dict[str, str] = {"app": "ok"}
    healthy = True

    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        status["postgres"] = "ok"
    except Exception:  # noqa: BLE001
        status["postgres"] = "error"
        healthy = False

    try:
        await app.state.redis.ping()
        status["redis"] = "ok"
    except Exception:  # noqa: BLE001
        status["redis"] = "error"
        healthy = False

    try:
        async with httpx.AsyncClient(timeout=3) as client:
            r = await client.get(f"{settings.chroma_url}/api/v2/heartbeat")
        status["chromadb"] = "ok" if r.status_code == 200 else "error"
        if r.status_code != 200:
            healthy = False
    except Exception:  # noqa: BLE001
        status["chromadb"] = "error"
        healthy = False

    return JSONResponse(
        status_code=200 if healthy else 503,
        content=status,
    )
