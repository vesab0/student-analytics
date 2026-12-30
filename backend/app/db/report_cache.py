from app.core.redis import redis_client

# The key changes with every new answer or import. The expiry clears old entries and
# covers changes the key does not see, such as a new model file.
SECONDS = 3600


def key(checkin_id: int, answers: int, previous_id: int | None, previous_answers: int, run_id: int) -> str:
    return f"report:{checkin_id}:{answers}:{previous_id}:{previous_answers}:{run_id}"


async def get(name: str) -> str | None:
    return await redis_client.get(name)


async def put(name: str, value: str) -> None:
    await redis_client.set(name, value, ex=SECONDS)
