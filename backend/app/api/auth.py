import hashlib
import secrets
import time

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_token_payload, require_role
from app.core.config import settings
from app.core.redis import get_redis
from app.core.security import create_access_token, decode_invite_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import InviteAccept, LoginRequest, Token, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

_DUMMY_HASH = hash_password("dummy-password-for-timing")

REFRESH_COOKIE = "refresh_token"
# The path the browser sees: the web server serves this API under /api.
_COOKIE = {"path": "/api/auth", "httponly": True, "samesite": "strict", "secure": settings.app_url.startswith("https")}


def _refresh_key(token: str) -> str:
    return f"refresh:{hashlib.sha256(token.encode()).hexdigest()}"


def _refresh_ttl() -> int:
    return settings.refresh_token_expire_days * 24 * 3600


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(REFRESH_COOKIE, token, max_age=_refresh_ttl(), **_COOKIE)


def _access_token(user: User) -> Token:
    token, _, ttl = create_access_token(user.id, user.role)
    return Token(access_token=token, expires_in=ttl)


@router.post("/invite/accept", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def accept_invite(body: InviteAccept, db: AsyncSession = Depends(get_db)):
    try:
        email, role = decode_invite_token(body.token)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "This invite link is invalid or has expired")
    user = User(email=email, hashed_password=hash_password(body.password), role=role)
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    return user


@router.post("/login", response_model=Token)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    email = body.email.lower()
    ip = request.client.host if request.client else "unknown"
    fail_key = f"login_fail:{ip}:{email}"

    attempts = int(await redis.get(fail_key) or 0)
    if attempts >= settings.login_max_attempts:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts. Wait a few minutes and try again.")

    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    ok = verify_password(body.password, user.hashed_password if user else _DUMMY_HASH)
    if not (user and ok and user.is_active):
        pipe = redis.pipeline()
        pipe.incr(fail_key)
        pipe.expire(fail_key, settings.login_window_seconds)
        await pipe.execute()
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    await redis.delete(fail_key)
    refresh_token = secrets.token_urlsafe(32)
    await redis.set(_refresh_key(refresh_token), user.id, ex=_refresh_ttl())
    _set_refresh_cookie(response, refresh_token)
    return _access_token(user)


@router.post("/refresh", response_model=Token)
async def refresh(
    response: Response,
    refresh_token: str | None = Cookie(None),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    # Each use restarts the countdown. The token is not replaced, so two tabs refreshing at once both succeed.
    user_id = await redis.getex(_refresh_key(refresh_token), ex=_refresh_ttl()) if refresh_token else None
    user = await db.get(User, int(user_id)) if user_id else None
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your session has ended, log in again")
    _set_refresh_cookie(response, refresh_token)
    return _access_token(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    refresh_token: str | None = Cookie(None),
    payload: dict = Depends(get_token_payload),
    redis: Redis = Depends(get_redis),
):
    remaining = max(int(payload["exp"] - time.time()), 1)
    await redis.set(f"denylist:{payload['jti']}", "1", ex=remaining)
    if refresh_token:
        await redis.delete(_refresh_key(refresh_token))
    response.delete_cookie(REFRESH_COOKIE, **_COOKIE)


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(get_current_user)):
    return user


@router.get("/users", response_model=list[UserOut], dependencies=[Depends(require_role("admin"))])
async def list_users(db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(User).order_by(User.id))).scalars().all()
