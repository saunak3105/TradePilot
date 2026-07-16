"""Auth business logic (SRS FR-AUTH-1..5, TDD §12).

Kept framework-light: routers translate HTTP <-> service calls; this module
owns tokens, hashing, rotation, and audit writes.
"""

import random
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import (
    generate_opaque_token,
    hash_password,
    hash_token,
    refresh_token_expiry,
    verify_password,
)
from app.models.audit import AuditLog
from app.models.auth import RefreshToken, VerificationPurpose, VerificationToken
from app.models.user import User

logger = structlog.get_logger()

GOOGLE_TOKENINFO_URL = "https://oauth2.googleapis.com.com/tokeninfo"

# Valid Argon2 hash used as dummy for timing-safe password verification.
_DUMMY_HASH = hash_password("_dummy_timing_side_channel_")


def _now_aware() -> datetime:
    """Return current UTC time as timezone-aware datetime."""
    return datetime.now(UTC)


class AuthError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        self.detail = detail
        self.status_code = status_code


async def audit(
    db: AsyncSession,
    action: str,
    user_id: uuid.UUID | None = None,
    ip: str | None = None,
    user_agent: str | None = None,
    detail: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            user_id=user_id, action=action, ip_address=ip, user_agent=user_agent, detail=detail
        )
    )


async def signup(
    db: AsyncSession, email: str, password: str, full_name: str | None
) -> tuple[User, str]:
    """Create user + email-verification token. Returns (user, raw_verification_token)."""
    existing = await db.scalar(select(User).where(User.email == email.lower()))
    if existing:
        raise AuthError("An account with this email already exists", 409)

    user = User(email=email.lower(), hashed_password=hash_password(password), full_name=full_name)
    db.add(user)
    await db.flush()

    raw = generate_opaque_token()
    db.add(
        VerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            purpose=VerificationPurpose.EMAIL_VERIFY,
            expires_at=_now_aware() + timedelta(hours=settings.email_verification_expire_hours),
        )
    )
    await audit(db, "signup", user.id)
    await db.commit()
    return user, raw


async def verify_email(db: AsyncSession, raw_token: str) -> User:
    vt = await db.scalar(
        select(VerificationToken).where(
            VerificationToken.token_hash == hash_token(raw_token),
            VerificationToken.purpose == VerificationPurpose.EMAIL_VERIFY,
        )
    )
    if not vt or vt.used or vt.expires_at < _now_aware():
        raise AuthError("Invalid or expired verification token", 400)
    user = await db.get(User, vt.user_id)
    if user is None:
        raise AuthError("User not found", 404)
    vt.used = True
    user.is_verified = True
    await audit(db, "email_verified", user.id)
    await db.commit()
    return user


async def authenticate(
    db: AsyncSession, email: str, password: str, ip: str | None, user_agent: str | None
) -> tuple[User, str]:
    """Password login. Returns (user, raw_refresh_token)."""
    user = await db.scalar(select(User).where(User.email == email.lower()))
    # Always run verify_password to prevent timing side-channel on user existence.
    password_hash = user.hashed_password if user and user.hashed_password else _DUMMY_HASH
    valid_password = verify_password(password, password_hash)
    if not valid_password or not user:
        await audit(
            db, "login_failed", user.id if user else None, ip, user_agent, {"email": email.lower()}
        )
        await db.commit()
        raise AuthError("Invalid email or password", 401)
    if not user.is_active:
        raise AuthError("Account is disabled", 403)

    raw_refresh = await _issue_refresh(db, user.id, user_agent)
    await audit(db, "login", user.id, ip, user_agent)
    await db.commit()
    return user, raw_refresh


async def google_login(
    db: AsyncSession, id_token: str, ip: str | None, user_agent: str | None
) -> tuple[User, str]:
    """Verify Google ID token, upsert user, issue refresh token (FR-AUTH-2)."""
    async with httpx.AsyncClient(timeout=10) as client:
        resp = await client.get(GOOGLE_TOKENINFO_URL, params={"id_token": id_token})
    if resp.status_code != 200:
        raise AuthError("Invalid Google token", 401)
    claims = resp.json()
    if claims.get("aud") != settings.google_client_id:
        raise AuthError("Google token audience mismatch", 401)

    email = claims["email"].lower()
    sub = claims["sub"]

    user = await db.scalar(select(User).where(User.google_sub == sub))
    if user is None:
        user = await db.scalar(select(User).where(User.email == email))
        if user:
            user.google_sub = sub  # link Google to existing password account
        else:
            user = User(email=email, google_sub=sub, full_name=claims.get("name"), is_verified=True)
            db.add(user)
            await db.flush()
    if claims.get("email_verified") in (True, "true"):
        user.is_verified = True

    raw_refresh = await _issue_refresh(db, user.id, user_agent)
    await audit(db, "login_google", user.id, ip, user_agent)
    await db.commit()
    return user, raw_refresh


async def _issue_refresh(
    db: AsyncSession,
    user_id: uuid.UUID,
    user_agent: str | None,
    rotated_from: uuid.UUID | None = None,
) -> str:
    raw = generate_opaque_token()
    db.add(
        RefreshToken(
            user_id=user_id,
            token_hash=hash_token(raw),
            expires_at=refresh_token_expiry(),
            user_agent=user_agent,
            rotated_from=rotated_from,
        )
    )
    return raw


async def rotate_refresh(
    db: AsyncSession, raw_token: str, user_agent: str | None
) -> tuple[User, str]:
    """Rotation with reuse detection: presenting an already-rotated/revoked token
    revokes the whole family for that user (possible token theft)."""
    rt = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token))
    )
    if rt is None:
        raise AuthError("Invalid refresh token", 401)

    # Cleanup expired tokens probabilistically (1 in 10) to avoid latency on every refresh
    if random.randint(1, 10) == 1:  # noqa: S311
        await _cleanup_expired_tokens(db, rt.user_id)

    if rt.revoked:
        # Reuse detected -> revoke all active refresh tokens for this user.
        logger.warning("refresh_token_reuse_detected", user_id=str(rt.user_id))
        result = await db.scalars(
            select(RefreshToken).where(
                RefreshToken.user_id == rt.user_id, RefreshToken.revoked.is_(False)
            )
        )
        for tok in result:
            tok.revoked = True
        await audit(db, "refresh_reuse_detected", rt.user_id)
        await db.commit()
        raise AuthError("Refresh token reuse detected; all sessions revoked", 401)

    if rt.expires_at < _now_aware():
        raise AuthError("Refresh token expired", 401)

    user = await db.get(User, rt.user_id)
    if user is None or not user.is_active:
        raise AuthError("User not found or inactive", 401)

    rt.revoked = True
    raw_new = await _issue_refresh(db, user.id, user_agent, rotated_from=rt.id)
    await db.commit()
    return user, raw_new


async def logout(db: AsyncSession, raw_token: str) -> None:
    rt = await db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw_token))
    )
    if rt and not rt.revoked:
        rt.revoked = True
        await audit(db, "logout", rt.user_id)
    await db.commit()


async def request_password_reset(db: AsyncSession, email: str) -> tuple[User, str] | None:
    """Returns (user, raw_token) or None. Caller must NOT reveal whether the
    email exists (anti-enumeration)."""
    user = await db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        return None
    raw = generate_opaque_token()
    db.add(
        VerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw),
            purpose=VerificationPurpose.PASSWORD_RESET,
            expires_at=_now_aware() + timedelta(minutes=settings.password_reset_expire_minutes),
        )
    )
    await audit(db, "password_reset_requested", user.id)
    await db.commit()
    return user, raw


async def confirm_password_reset(db: AsyncSession, raw_token: str, new_password: str) -> User:
    vt = await db.scalar(
        select(VerificationToken).where(
            VerificationToken.token_hash == hash_token(raw_token),
            VerificationToken.purpose == VerificationPurpose.PASSWORD_RESET,
        )
    )
    if not vt or vt.used or vt.expires_at < _now_aware():
        raise AuthError("Invalid or expired reset token", 400)
    user = await db.get(User, vt.user_id)
    if user is None:
        raise AuthError("User not found", 404)

    vt.used = True
    user.hashed_password = hash_password(new_password)

    # FR-AUTH-4: session revocation on password reset
    result = await db.scalars(
        select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))
    )
    for tok in result:
        tok.revoked = True

    await audit(db, "password_reset_completed", user.id)
    await db.commit()
    return user


async def _cleanup_expired_tokens(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Remove expired non-revoked refresh tokens to prevent accumulation."""
    from sqlalchemy import update

    await db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked.is_(False),
            RefreshToken.expires_at < _now_aware(),
        )
        .values(revoked=True)
    )
