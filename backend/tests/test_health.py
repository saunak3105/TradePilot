"""Smoke test (TDD §18): app imports, routes mount, health endpoint responds."""

import app.main as main_module
from app.main import app


class FakeConnection:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def execute(self, _):
        return None


class FakeEngine:
    def connect(self):
        return FakeConnection()


class FakeRedis:
    async def ping(self):
        return True


class FakeResponse:
    status_code = 200


class FakeAsyncClient:
    def __init__(self, *_, **__):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    async def get(self, *_):
        return FakeResponse()


async def test_health_endpoint_responds(monkeypatch):
    monkeypatch.setattr(main_module, "engine", FakeEngine())
    monkeypatch.setattr(main_module.httpx, "AsyncClient", FakeAsyncClient)
    app.state.redis = FakeRedis()

    body = await main_module.health()
    assert body.status_code == 200  # noqa: S101
    import json

    data = json.loads(body.body)
    assert data == {  # noqa: S101
        "app": "ok",
        "postgres": "ok",
        "redis": "ok",
        "chromadb": "ok",
    }


def test_auth_routes_mounted():
    paths = set(app.openapi()["paths"])
    for expected in (
        "/api/v1/auth/signup",
        "/api/v1/auth/verify-email",
        "/api/v1/auth/login",
        "/api/v1/auth/google",
        "/api/v1/auth/refresh",
        "/api/v1/auth/logout",
        "/api/v1/auth/reset-password",
        "/api/v1/auth/reset-password/confirm",
        "/api/v1/users/me",
    ):
        assert expected in paths, f"missing route {expected}"  # noqa: S101
