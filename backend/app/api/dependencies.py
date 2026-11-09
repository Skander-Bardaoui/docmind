from __future__ import annotations

from uuid import UUID

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rate_limit import RateLimiter
from app.core.security import InvalidTokenError, decode_access_token
from app.db.models import User
from app.db.session import get_session

bearer_scheme = HTTPBearer(auto_error=False)

auth_rate_limiter = RateLimiter(settings.auth_rate_limit_per_minute)
chat_rate_limiter = RateLimiter(settings.chat_rate_limit_per_minute)


def _unauthorized(detail: str = "Authentification requise.") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_session),
) -> User:
    """Resolve the authenticated user from the bearer token."""
    if credentials is None:
        raise _unauthorized()

    try:
        user_id: UUID = decode_access_token(credentials.credentials)
    except InvalidTokenError as exc:
        raise _unauthorized("Jeton invalide ou expiré.") from exc

    user = await session.get(User, user_id)
    if user is None:
        raise _unauthorized("Jeton invalide ou expiré.")
    return user


async def enforce_auth_rate_limit(request: Request) -> None:
    """Limit register/login attempts per client address."""
    client_key = request.client.host if request.client else "unknown"
    await auth_rate_limiter.check(f"auth:{client_key}")


async def enforce_chat_rate_limit(
    user: User = Depends(get_current_user),
) -> None:
    """Limit chat requests per authenticated user."""
    await chat_rate_limiter.check(f"chat:{user.id}")
