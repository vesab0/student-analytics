"""What the teacher's page shows about the queue. Kept in Redis, because it is short-lived."""

from app.core.redis import redis_client

HEARTBEAT = "consumer:alive"
HEARTBEAT_SECONDS = 10


def _pending(checkin_id: int) -> str:
    return f"pending:{checkin_id}"


async def add_pending(checkin_id: int, submission_id: str) -> None:
    await redis_client.sadd(_pending(checkin_id), submission_id)
    await redis_client.expire(_pending(checkin_id), 24 * 3600)


async def remove_pending(checkin_id: int, submission_id: str) -> None:
    await redis_client.srem(_pending(checkin_id), submission_id)


async def pending(checkin_id: int) -> set[str]:
    return set(await redis_client.smembers(_pending(checkin_id)))


async def heartbeat() -> None:
    await redis_client.set(HEARTBEAT, "1", ex=HEARTBEAT_SECONDS)


async def consumer_running() -> bool:
    return bool(await redis_client.exists(HEARTBEAT))
