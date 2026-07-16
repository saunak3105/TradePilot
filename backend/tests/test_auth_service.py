"""Auth service unit tests — covers the 287-line auth_service.py module."""

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import generate_opaque_token, hash_token
from app.models.auth import VerificationPurpose, VerificationToken
from app.models.user import User, UserRole, UserTier
from app.services import auth_service
from app.services.auth_service import _now_aware


@pytest_asyncio.fixture
async def user(db_session: AsyncSession) -> User:
    from app.core.security import hash_password

    user = User(
        email="test@example.com",
        hashed_password=hash_password("StrongPass1!"),
        full_name="Test User",
        tier=UserTier.FREE,
        role=UserRole.USER,
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return user


# ---- Signup ----


async def test_signup_creates_user(db_session: AsyncSession):
    user, raw_token = await auth_service.signup(
        db_session, "new@example.com", "StrongPass1!", "New User"
    )
    assert user.email == "new@example.com"  # noqa: S101
    assert user.full_name == "New User"  # noqa: S101
    assert raw_token  # noqa: S101


async def test_signup_duplicate_email_raises(db_session: AsyncSession, user: User):
    with pytest.raises(auth_service.AuthError) as exc_info:
        await auth_service.signup(db_session, "test@example.com", "StrongPass1!", None)
    assert exc_info.value.status_code == 409  # noqa: S101


async def test_signup_lowercases_email(db_session: AsyncSession):
    user, _ = await auth_service.signup(db_session, "UPPER@EXAMPLE.COM", "StrongPass1!", None)
    assert user.email == "upper@example.com"  # noqa: S101


# ---- Verify Email ----


async def test_verify_email_success(db_session: AsyncSession, user: User):
    from datetime import timedelta

    raw = generate_opaque_token()
    vt = VerificationToken(
        user_id=user.id,
        token_hash=hash_token(raw),
        purpose=VerificationPurpose.EMAIL_VERIFY,
        expires_at=_now_aware() + timedelta(hours=24),
    )
    db_session.add(vt)
    await db_session.commit()

    verified = await auth_service.verify_email(db_session, raw)
    assert verified.is_verified is True  # noqa: S101


async def test_verify_email_invalid_token(db_session: AsyncSession):
    with pytest.raises(auth_service.AuthError) as exc_info:
        await auth_service.verify_email(db_session, "totally-invalid-token")
    assert exc_info.value.status_code == 400  # noqa: S101


# ---- Authenticate ----


async def test_authenticate_success(db_session: AsyncSession, user: User):
    result = await auth_service.authenticate(
        db_session, "test@example.com", "StrongPass1!", "127.0.0.1", "test-agent"
    )
    assert result is not None  # noqa: S101
    logged_in_user, raw_refresh = result
    assert logged_in_user.id == user.id  # noqa: S101
    assert raw_refresh  # noqa: S101


async def test_authenticate_wrong_password(db_session: AsyncSession, user: User):
    with pytest.raises(auth_service.AuthError) as exc_info:
        await auth_service.authenticate(
            db_session, "test@example.com", "WrongPass1!", "127.0.0.1", "test-agent"
        )
    assert exc_info.value.status_code == 401  # noqa: S101


async def test_authenticate_nonexistent_user(db_session: AsyncSession):
    with pytest.raises(auth_service.AuthError) as exc_info:
        await auth_service.authenticate(
            db_session, "nobody@example.com", "StrongPass1!", "127.0.0.1", "test-agent"
        )
    assert exc_info.value.status_code == 401  # noqa: S101


# ---- Token Rotation ----


async def test_rotate_refresh_success(db_session: AsyncSession, user: User):
    # Issue a refresh token
    raw = await auth_service._issue_refresh(db_session, user.id, "test-agent")
    await db_session.commit()

    # Rotate it
    new_user, new_raw = await auth_service.rotate_refresh(db_session, raw, "test-agent")
    assert new_user.id == user.id  # noqa: S101
    assert new_raw != raw  # noqa: S101


async def test_rotate_refresh_reuse_detection(db_session: AsyncSession, user: User):
    raw = await auth_service._issue_refresh(db_session, user.id, "test-agent")
    await db_session.commit()

    # First rotation — should succeed
    await auth_service.rotate_refresh(db_session, raw, "test-agent")

    # Second rotation with same token — reuse detected
    with pytest.raises(auth_service.AuthError) as exc_info:
        await auth_service.rotate_refresh(db_session, raw, "test-agent")
    assert exc_info.value.status_code == 401  # noqa: S101
    assert "reuse" in exc_info.value.detail.lower()  # noqa: S101


# ---- Password Reset ----


async def test_password_reset_flow(db_session: AsyncSession, user: User):
    result = await auth_service.request_password_reset(db_session, "test@example.com")
    assert result is not None  # noqa: S101
    reset_user, raw_token = result
    assert reset_user.id == user.id  # noqa: S101

    # Confirm reset
    await auth_service.confirm_password_reset(db_session, raw_token, "NewStrongPass2!")
    await db_session.commit()

    # Verify old password no longer works
    with pytest.raises(auth_service.AuthError):
        await auth_service.authenticate(
            db_session, "test@example.com", "StrongPass1!", "127.0.0.1", "test-agent"
        )

    # Verify new password works
    result = await auth_service.authenticate(
        db_session, "test@example.com", "NewStrongPass2!", "127.0.0.1", "test-agent"
    )
    assert result is not None  # noqa: S101


async def test_password_reset_nonexistent_email(db_session: AsyncSession):
    result = await auth_service.request_password_reset(db_session, "nobody@example.com")
    assert result is None  # noqa: S101


# ---- Logout ----


async def test_logout_revokes_token(db_session: AsyncSession, user: User):
    raw = await auth_service._issue_refresh(db_session, user.id, "test-agent")
    await db_session.commit()

    await auth_service.logout(db_session, raw)
    await db_session.commit()

    # Token should now be revoked — rotation should fail with reuse detection
    with pytest.raises(auth_service.AuthError):
        await auth_service.rotate_refresh(db_session, raw, "test-agent")
