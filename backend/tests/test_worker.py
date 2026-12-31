import asyncio

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.exc import OperationalError

from app.worker import __main__ as worker


def unreachable() -> OperationalError:
    return OperationalError("SELECT 1", {}, ConnectionRefusedError())


async def test_save_retries_while_the_database_is_unreachable(monkeypatch):
    tries = []

    async def flaky(db, raw):
        tries.append(raw)
        if len(tries) < 3:
            raise unreachable()
        return "saved"

    monkeypatch.setattr(worker, "handle", flaky)
    monkeypatch.setattr(worker, "RETRY_SECONDS", 0)
    assert await worker.save(b"message") == "saved"
    assert len(tries) == 3


async def test_save_does_not_retry_errors_that_retrying_cannot_fix(monkeypatch):
    tries = []

    async def broken(db, raw):
        tries.append(raw)
        raise ValueError("bug")

    monkeypatch.setattr(worker, "handle", broken)
    with pytest.raises(ValueError):
        await worker.save(b"message")
    assert len(tries) == 1


async def test_heartbeat_keeps_going_while_redis_is_down(monkeypatch):
    beats = []

    async def down():
        beats.append(1)
        raise RedisConnectionError("refused")

    monkeypatch.setattr(worker.queue_state, "heartbeat", down)
    monkeypatch.setattr(worker.queue_state, "HEARTBEAT_SECONDS", 0.03)
    task = asyncio.create_task(worker.beat())
    await asyncio.sleep(0.1)
    assert not task.done() and len(beats) >= 2
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task


async def test_heartbeat_does_not_hide_bugs(monkeypatch):
    async def broken():
        raise ValueError("bug")

    monkeypatch.setattr(worker.queue_state, "heartbeat", broken)
    with pytest.raises(ValueError):
        await worker.beat()
