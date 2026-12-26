"""Puts faulty messages straight on the queue, to show that the consumer rejects them.

    docker compose exec api python -m app.scripts.send_bad_answers <check-in number>

The check-in's page then lists each rejection with its reason.
"""

import asyncio
import sys
import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.core import kafka
from app.db.session import SessionLocal
from app.models import CheckinQuestion, Submission


async def main(checkin_id: int) -> None:
    async with SessionLocal() as db:
        question = await db.scalar(
            select(CheckinQuestion.question_id).where(CheckinQuestion.checkin_id == checkin_id).limit(1)
        )
        saved = await db.scalar(select(Submission.id).where(Submission.checkin_id == checkin_id).limit(1))
    if question is None:
        sys.exit(f"There is no check-in {checkin_id}")

    def message(submission_id: uuid.UUID, answers: str) -> bytes:
        now = datetime.now(timezone.utc).isoformat()
        return (
            f'{{"submission_id": "{submission_id}", "checkin_id": {checkin_id}, "source": "live", '
            f'"received_at": "{now}", "answers": {answers}}}'
        ).encode()

    bad = {
        "an answer that does not exist": message(uuid.uuid4(), f'{{"{question}": 99}}'),
        "a question that is not asked": message(uuid.uuid4(), '{"999999": 1}'),
        "a broken message": b"not json",
    }
    if saved:
        bad["a repeat of a saved answer"] = message(saved, f'{{"{question}": 1}}')
    try:
        for name, value in bad.items():
            await kafka.publish(str(checkin_id), value)
            print(f"Sent {name}")
    finally:
        await kafka.stop()


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit("Usage: python -m app.scripts.send_bad_answers <check-in number>")
    asyncio.run(main(int(sys.argv[1])))
