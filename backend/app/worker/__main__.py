import asyncio
import logging
import signal

from aiokafka import AIOKafkaConsumer, TopicPartition
from aiokafka.errors import CommitFailedError, KafkaError
from redis.exceptions import RedisError
from sqlalchemy.exc import InterfaceError, OperationalError

from app.core.config import settings
from app.db import queue_state
from app.db.session import SessionLocal
from app.worker.save import handle

GROUP = "answer-saver"
UNREACHABLE = (OperationalError, InterfaceError, RedisError, OSError)
RETRY_SECONDS = 2
log = logging.getLogger("consumer")


async def start() -> AIOKafkaConsumer:
    while True:
        consumer = AIOKafkaConsumer(
            settings.answers_topic,
            bootstrap_servers=settings.kafka_bootstrap_servers,
            group_id=GROUP,
            enable_auto_commit=False,
            auto_offset_reset="earliest",
        )
        try:
            await consumer.start()
            return consumer
        except (KafkaError, OSError) as error:
            await consumer.stop()
            log.warning("Kafka is not ready: %s", error)
            await asyncio.sleep(3)


async def beat() -> None:
    while True:
        try:
            await queue_state.heartbeat()
        except (RedisError, OSError):
            log.warning("Could not reach Redis")
        await asyncio.sleep(queue_state.HEARTBEAT_SECONDS / 3)


async def save(raw: bytes) -> str | None:
    while True:
        try:
            async with SessionLocal() as db:
                return await handle(db, raw)
        except UNREACHABLE:
            log.exception("Could not save a message, trying again")
            await asyncio.sleep(RETRY_SECONDS)


async def consume() -> None:
    consumer = await start()
    beating = asyncio.create_task(beat())
    log.info("Reading topic %s", settings.answers_topic)
    try:
        async for message in consumer:
            reason = await save(message.value)
            if reason:
                log.info("Rejected partition %s offset %s: %s", message.partition, message.offset, reason)
            try:
                await consumer.commit({TopicPartition(message.topic, message.partition): message.offset + 1})
            except CommitFailedError:
                log.warning("Partitions moved to another consumer, the message will be read again")
    finally:
        beating.cancel()
        await consumer.stop()


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    task = asyncio.create_task(consume())
    for sig in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(sig, task.cancel)
    try:
        await task
    except asyncio.CancelledError:
        log.info("Stopped")


if __name__ == "__main__":
    asyncio.run(main())
