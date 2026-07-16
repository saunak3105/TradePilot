"""Auth endpoints (TDD §8)."""

from fastapi import APIRouter, BackgroundTasks, Request

from app.core.deps import DB
from app.core.rate_limit import limiter
from app.core.security import create_access_token
from app.schemas.auth import (
    EmailVerifyRequest,
    GoogleLoginRequest,
    LoginRequest,
    LogoutRequest,
    Message,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshRequest,
    SignupRequest,
    TokenPair,
    UserOut,
)
from app.services import auth_service
from app.utils.mailer import send_password_reset_email, send_verification_email
from app.utils.request import client_meta

router = APIRouter(prefix="/auth", tags=["auth"])


def _pair(user, raw_refresh: str) -> TokenPair:
    return TokenPair(
        access_token=create_access_token(str(user.id), user.tier.value, user.role.value),
        refresh_token=raw_refresh,
    )


@router.post("/signup", response_model=UserOut, status_code=201)
@limiter.limit("5/minute")
async def signup(request: Request, body: SignupRequest, db: DB, background: BackgroundTasks):
    user, raw_token = await auth_service.signup(db, body.email, body.password, body.full_name)
    background.add_task(send_verification_email, user.email, raw_token)
    return user


@router.post("/verify-email", response_model=Message)
async def verify_email(body: EmailVerifyRequest, db: DB):
    await auth_service.verify_email(db, body.token)
    return Message(detail="Email verified")


@router.post("/login", response_model=TokenPair)
@limiter.limit("10/minute")
async def login(request: Request, body: LoginRequest, db: DB):
    ip, ua = client_meta(request)
    user, raw_refresh = await auth_service.authenticate(db, body.email, body.password, ip, ua)
    return _pair(user, raw_refresh)


@router.post("/google", response_model=TokenPair)
@limiter.limit("10/minute")
async def google(body: GoogleLoginRequest, db: DB, request: Request):
    ip, ua = client_meta(request)
    user, raw_refresh = await auth_service.google_login(db, body.id_token, ip, ua)
    return _pair(user, raw_refresh)


@router.post("/refresh", response_model=TokenPair)
async def refresh(body: RefreshRequest, db: DB, request: Request):
    ip, ua = client_meta(request)
    user, raw_refresh = await auth_service.rotate_refresh(db, body.refresh_token, ua)
    return _pair(user, raw_refresh)


@router.post("/logout", response_model=Message)
async def logout(body: LogoutRequest, db: DB):
    await auth_service.logout(db, body.refresh_token)
    return Message(detail="Logged out")


@router.post("/reset-password", response_model=Message)
@limiter.limit("3/minute")
async def reset_password(
    request: Request, body: PasswordResetRequest, db: DB, background: BackgroundTasks
):
    result = await auth_service.request_password_reset(db, body.email)
    if result:
        user, raw_token = result
        background.add_task(send_password_reset_email, user.email, raw_token)
    # Same response either way — never reveal whether an email is registered.
    return Message(detail="If that email is registered, a reset link has been sent")


@router.post("/reset-password/confirm", response_model=Message)
async def reset_password_confirm(body: PasswordResetConfirm, db: DB):
    await auth_service.confirm_password_reset(db, body.token, body.new_password)
    return Message(detail="Password updated; all sessions revoked")
