from datetime import UTC, datetime, timedelta
from secrets import token_urlsafe
from typing import Any

import jwt
from passlib.context import CryptContext

from app.core.config import get_settings

password_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(password: str) -> str:
    return password_context.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_context.verify(password, password_hash)
    except ValueError:
        return False


def create_access_token(user_id: str, role: str) -> str:
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(
        minutes=settings.auth_access_token_ttl_minutes
    )
    payload = {
        "sub": user_id,
        "role": role,
        "type": "access",
        "iat": datetime.now(UTC),
        "exp": expires,
        "jti": token_urlsafe(24),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def create_refresh_token(user_id: str) -> tuple[str, str, datetime]:
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(
        days=settings.auth_refresh_token_ttl_days
    )
    jti = token_urlsafe(32)
    payload = {
        "sub": user_id,
        "type": "refresh",
        "iat": datetime.now(UTC),
        "exp": expires,
        "jti": jti,
    }
    return (
        jwt.encode(payload, settings.jwt_secret, algorithm="HS256"),
        jti,
        expires,
    )


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
