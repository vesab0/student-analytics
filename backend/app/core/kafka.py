"""The producer side of the queue. Students' answers are published here and saved by the consumer."""

import asyncio

from aiokafka import AIOKafkaProducer
from aiokafka.errors import KafkaError

from app.core.config import settings

_producer: AIOKafkaProducer | None = None
_lock = asyncio.Lock()


class QueueUnavailable(Exception):
    pass


async def _connected() -> AIOKafkaProducer:
    global _producer
    async with _lock:
        if _producer is None:
            # acks="all" and idempotence: an accepted answer is stored by Kafka, and only once per send
            producer = AIOKafkaProducer(
                bootstrap_servers=settings.kafka_bootstrap_servers,
                acks="all",
                enable_idempotence=True,
                request_timeout_ms=5000,
            )
            try:
                await producer.start()
            except BaseException:
                await producer.stop()
                raise
            _producer = producer
        return _producer


async def publish(key: str, value: bytes) -> None:
    """Returns once Kafka has the message. Messages with the same key stay in order."""
    try:
        async with asyncio.timeout(10):
            producer = await _connected()
            await producer.send_and_wait(settings.answers_topic, value, key=key.encode())
    except (KafkaError, OSError, TimeoutError) as error:
        raise QueueUnavailable from error


async def stop() -> None:
    global _producer
    if _producer is not None:
        await _producer.stop()
        _producer = None
