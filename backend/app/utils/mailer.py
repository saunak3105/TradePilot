"""Email sender stub (FR-AUTH-1). Uses fastapi-mail when configured; logs otherwise.
Point MAIL_SERVER at Mailpit/MailHog in dev, a real provider before launch."""

import structlog
from fastapi_mail import ConnectionConfig, FastMail, MessageSchema, MessageType

from app.core.config import settings

logger = structlog.get_logger()


def _config() -> ConnectionConfig:
    return ConnectionConfig(
        MAIL_USERNAME=settings.mail_username,
        MAIL_PASSWORD=settings.mail_password,  # type: ignore[arg-type]
        MAIL_FROM=settings.mail_from,
        MAIL_SERVER=settings.mail_server,
        MAIL_PORT=settings.mail_port,
        MAIL_STARTTLS=True,
        MAIL_SSL_TLS=False,
        SUPPRESS_SEND=1 if settings.mail_suppress_send else 0,
        USE_CREDENTIALS=bool(settings.mail_username),
    )


async def send_email(to: str, subject: str, body: str) -> None:
    if settings.mail_suppress_send:
        # Dev mode: surface the token/link in logs instead of sending.
        logger.info("email_suppressed", to=to, subject=subject, body=body)
        return
    message = MessageSchema(
        subject=subject, recipients=[to], body=body, subtype=MessageType.plain  # type: ignore[list-item]
    )
    await FastMail(_config()).send_message(message)


async def send_verification_email(to: str, token: str) -> None:
    await send_email(to, "Verify your TradePilot account", f"Your verification token: {token}")


async def send_password_reset_email(to: str, token: str) -> None:
    await send_email(
        to,
        "Reset your TradePilot password",
        f"Your password reset token (expires in 30 minutes): {token}",
    )
