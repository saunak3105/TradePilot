"""Shared FastAPI dependencies: current user, tier gates."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User, UserTier

bearer_scheme = HTTPBearer(auto_error=False)

DB = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)] = None,
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token")
    user = await db.scalar(select(User).where(User.id == payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]

_TIER_ORDER = {UserTier.FREE: 0, UserTier.PRO: 1, UserTier.PREMIUM: 2}


def require_tier(minimum: UserTier):
    """Gateway tier enforcement (SRS FR-AUTH-5). Usage:

    @router.get("/x", dependencies=[Depends(require_tier(UserTier.PRO))])
    """

    async def _check(user: CurrentUser) -> User:
        if _TIER_ORDER[user.tier] < _TIER_ORDER[minimum]:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"This feature requires the {minimum.value} tier or higher",
            )
        return user

    return _check
