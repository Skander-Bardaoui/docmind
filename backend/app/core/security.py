from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

_password_hash = PasswordHash.recommended()

# Used to keep login timing similar when the email is unknown.
_DUMMY_PASSWORD_HASH = _password_hash.hash("docmind-dummy-password")


class InvalidTokenError(ValueError):
    """Raised when a JWT is missing a usable subject or has expired."""


def hash_password(password: str) -> str:
    """Hash a password with Argon2."""
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Check a password against an Argon2 hash."""
    try:
        return _password_hash.verify(password, password_hash)
    except (ValueError, TypeError):
        return False


def consume_dummy_password_hash(password: str) -> None:
    """Run a hash verification to equalize timing for unknown emails."""
    verify_password(password, _DUMMY_PASSWORD_HASH)


def create_access_token(user_id: UUID) -> str:
    """Create a signed JWT carrying the user id as subject."""
    issued_at = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "iat": issued_at,
        "exp": issued_at + timedelta(minutes=settings.access_token_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> UUID:
    """Decode a JWT and return its user id, raising InvalidTokenError otherwise."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        subject = payload.get("sub")
        if not isinstance(subject, str):
            raise InvalidTokenError("Token subject is missing.")
        return UUID(subject)
    except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
        raise InvalidTokenError("Invalid or expired token.") from exc


def access_token_expires_in() -> int:
    """Return the access token lifetime in seconds."""
    return settings.access_token_expire_minutes * 60
