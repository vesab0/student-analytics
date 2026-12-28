"""Checks one message and saves it, or records why it was rejected.

Kafka can deliver a message again (for example after a crash), so saving one twice must change nothing.
"""

from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import queue_state
from app.models import (
    Checkin,
    CheckinQuestion,
    CheckinTotal,
    Classroom,
    QuestionOption,
    RejectedSubmission,
    Submission,
    SubmissionAnswer,
)
from app.schemas.answers import AnswerMessage


async def handle(db: AsyncSession, raw: bytes) -> str | None:
    """Commits the result. Returns the reason if the message was rejected."""
    try:
        message = AnswerMessage.model_validate_json(raw)
    except ValidationError:
        reason = "The message is not a set of answers"
        await _reject(db, None, None, reason)
        await db.commit()
        return reason

    # Locked until commit, so two consumers cannot both take the last place in a class
    checkin = await db.scalar(select(Checkin).where(Checkin.id == message.checkin_id).with_for_update())
    existing = await db.get(Submission, message.submission_id)
    if existing and (existing.checkin_id, existing.received_at) == (message.checkin_id, message.received_at):
        reason = None  # this very message was saved before
    else:
        reason = await _problem(db, checkin, existing, message)
        if reason:
            await _reject(db, checkin, message, reason)
        else:
            await _save(db, message)
    await db.commit()
    await queue_state.remove_pending(message.checkin_id, str(message.submission_id))
    return reason


async def _problem(
    db: AsyncSession, checkin: Checkin | None, existing: Submission | None, message: AnswerMessage
) -> str | None:
    if checkin is None:
        return "The check-in no longer exists"
    if existing is not None:
        return "Repeated submission"
    if checkin.status == "draft":
        return "The check-in is not open"
    # Answers accepted before closing still count, even if they are processed after it
    if checkin.closed_at is not None and message.received_at > checkin.closed_at:
        return "The check-in was already closed"

    asked = set(
        await db.scalars(select(CheckinQuestion.question_id).where(CheckinQuestion.checkin_id == checkin.id))
    )
    for question_id in message.answers:
        if question_id not in asked:
            return f"Question {question_id} is not in this check-in"
    rows = await db.execute(
        select(QuestionOption.question_id, QuestionOption.code).where(
            QuestionOption.question_id.in_(list(message.answers))
        )
    )
    valid = set(rows.tuples())
    for question_id, code in message.answers.items():
        if (question_id, code) not in valid:
            return f"Answer {code} does not exist for question {question_id}"

    size = await db.scalar(select(Classroom.size).where(Classroom.id == checkin.class_id))
    received = await db.scalar(select(func.count()).select_from(Submission).where(Submission.checkin_id == checkin.id))
    if received >= size:
        return f"The class already has {size} answers"
    return None


async def _save(db: AsyncSession, message: AnswerMessage) -> None:
    db.add(
        Submission(
            id=message.submission_id,
            checkin_id=message.checkin_id,
            source=message.source,
            received_at=message.received_at,
        )
    )
    await db.flush()
    db.add_all(
        SubmissionAnswer(submission_id=message.submission_id, question_id=q, option_code=c)
        for q, c in message.answers.items()
    )
    # One statement for all the answers: a round trip per question slowed the consumer down
    totals = insert(CheckinTotal).values(
        [
            {
                "checkin_id": message.checkin_id,
                "question_id": question_id,
                "option_code": code,
                "source": message.source,
                "count": 1,
            }
            for question_id, code in message.answers.items()
        ]
    )
    await db.execute(
        totals.on_conflict_do_update(
            index_elements=["checkin_id", "question_id", "option_code", "source"],
            set_={"count": CheckinTotal.count + 1},
        )
    )


async def _reject(db: AsyncSession, checkin: Checkin | None, message: AnswerMessage | None, reason: str) -> None:
    await db.execute(
        insert(RejectedSubmission)
        .values(
            checkin_id=checkin.id if checkin else None,
            submission_id=message.submission_id if message else None,
            received_at=message.received_at if message else None,
            reason=reason,
            rejected_at=datetime.now(timezone.utc),
        )
        .on_conflict_do_nothing(index_elements=["submission_id", "received_at"])
    )
