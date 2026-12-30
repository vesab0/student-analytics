from app.core.redis import redis_client

PREFIX = "survey:"
# Question edits clear the cache. This covers changes made outside the API, such as seeding.
SECONDS = 600


def _key(checkin_id: int, run_id: int | None) -> str:
    return f"{PREFIX}{checkin_id}:{run_id}"


async def get(checkin_id: int, run_id: int | None) -> str | None:
    return await redis_client.get(_key(checkin_id, run_id))


async def put(checkin_id: int, run_id: int | None, value: bytes) -> None:
    await redis_client.set(_key(checkin_id, run_id), value, ex=SECONDS)


async def clear() -> None:
    keys = [key async for key in redis_client.scan_iter(f"{PREFIX}*")]
    if keys:
        await redis_client.delete(*keys)
