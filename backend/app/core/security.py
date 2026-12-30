import uuid
from datetime import datetime, timedelta, timezone

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _hasher.verify(hashed, password)
    except (VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: int, role: str) -> tuple[str, str, int]:
    jti = uuid.uuid4().hex
    ttl = settings.access_token_expire_minutes * 60
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "role": role,
        "jti": jti,
        "iat": now,
        "exp": now + timedelta(seconds=ttl),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm), jti, ttl


# The audience keeps the two kinds of token apart: an invite is refused as a login and the other way round.
INVITE_AUDIENCE = "invite"


def create_invite_token(email: str, role: str) -> str:
    expires = datetime.now(timezone.utc) + timedelta(days=settings.invite_expire_days)
    payload = {"email": email, "role": role, "aud": INVITE_AUDIENCE, "exp": expires}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_invite_token(token: str) -> tuple[str, str]:
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
        audience=INVITE_AUDIENCE,
        options={"require": ["exp", "aud", "email", "role"]},
    )
    return payload["email"], payload["role"]


def decode_access_token(token: str) -> dict:
    return jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub", "jti"]},
    )
