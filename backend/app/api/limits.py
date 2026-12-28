"""Request limits for the pages that need no login, counted per client address in Redis."""

from fastapi import Depends, HTTPException, Request, status
from redis.asyncio import Redis

from app.core.config import settings
from app.core.redis import get_redis


async def _count(redis: Redis, request: Request, name: str, limit: int, window: int) -> None:
    ip = request.client.host if request.client else "unknown"
    key = f"limit:{name}:{ip}"
    pipe = redis.pipeline()
    pipe.incr(key)
    pipe.expire(key, window, nx=True)  # the window starts at the first request
    count, _ = await pipe.execute()
    if count > limit:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Too many requests, wait a moment and try again",
            headers={"Retry-After": str(max(await redis.ttl(key), 1))},
        )


async def limit_public(request: Request, redis: Redis = Depends(get_redis)) -> None:
    await _count(redis, request, "public", settings.public_max_requests, settings.public_window_seconds)


async def limit_help(request: Request, redis: Redis = Depends(get_redis)) -> None:
    await _count(redis, request, "help", settings.help_max_requests, settings.help_window_seconds)
