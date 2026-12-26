import pytest

from app.core import kafka
from app.db.session import SessionLocal
from app.worker.save import handle


class Queue:
    """Stands in for Kafka. Messages are processed at once, unless the consumer is paused."""

    def __init__(self):
        self.paused = False
        self.waiting: list[bytes] = []
        self.sent: list[bytes] = []

    async def publish(self, key: str, value: bytes) -> None:
        self.sent.append(value)
        self.waiting.append(value)
        if not self.paused:
            await self.consume()

    async def consume(self) -> list[str | None]:
        reasons = []
        while self.waiting:
            async with SessionLocal() as db:
                reasons.append(await handle(db, self.waiting.pop(0)))
        return reasons


@pytest.fixture(autouse=True)
def queue(monkeypatch):
    fake = Queue()
    monkeypatch.setattr(kafka, "publish", fake.publish)
    return fake
