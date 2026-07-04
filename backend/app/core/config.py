"""Application settings, fully env-driven via pydantic-settings."""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")

    # App
    app_name: str = "TradePilot AI"
    api_v1_prefix: str = "/api/v1"
    debug: bool = False

    # Infra
    database_url: str = "postgresql+asyncpg://tradepilot:tradepilot_dev@localhost:5432/tradepilot"
    redis_url: str = "redis://localhost:6379/0"
    chroma_url: str = "http://localhost:8000"

    # Security (TDD §12 / SRS FR-AUTH-3)
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 30

    # CORS
    cors_origins: list[str] = ["http://localhost:3000"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors(cls, v: str | list[str]) -> list[str]:
        if isinstance(v, str):
            import json

            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return [o.strip() for o in v.split(",") if o.strip()]
        return v

    # Google OAuth (FR-AUTH-2)
    google_client_id: str = ""
    google_client_secret: str = ""

    # Mail (verification / reset)
    mail_username: str = ""
    mail_password: str = ""
    mail_from: str = "noreply@tradepilot.dev"
    mail_server: str = "localhost"
    mail_port: int = 1025
    mail_suppress_send: bool = True

    # Token lifetimes for email flows
    email_verification_expire_hours: int = 24
    password_reset_expire_minutes: int = 30  # SRS FR-AUTH-4


def _validate_settings(s: Settings) -> Settings:
    if not s.jwt_secret:
        raise RuntimeError(
            "JWT_SECRET is not set. Generate with: "
            'python -c "import secrets; print(secrets.token_urlsafe(64))"'
        )
    if s.jwt_secret in ("change-me", ""):
        raise RuntimeError("JWT_SECRET must not be the default placeholder.")
    return s


@lru_cache
def get_settings() -> Settings:
    return _validate_settings(Settings())


settings = get_settings()
