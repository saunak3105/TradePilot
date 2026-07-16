"""Request utility helpers."""

from fastapi import Request


def client_meta(request: Request) -> tuple[str | None, str | None]:
    """Extract client IP (respecting X-Forwarded-For) and User-Agent."""
    forwarded = request.headers.get("x-forwarded-for")
    ip = (
        forwarded.split(",")[0].strip()
        if forwarded
        else (request.client.host if request.client else None)
    )
    return ip, request.headers.get("user-agent")
