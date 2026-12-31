from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import DataError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import queue_state
from app.db.answers import answer_count, class_size, invalid_answer
from app.models import Checkin, RejectedSubmission, Submission, SubmissionAnswer
from app.schemas.answers import AnswerMessage


async def handle(db: AsyncSession, raw: bytes) -> str | None:
    try:
        message = AnswerMessage.model_validate_json(raw)
    except ValidationError:
        reason = "The message is not a set of answers"
        await _reject(db, None, None, reason)
        await db.commit()
        return reason

    try:
        reason = await _check_and_save(db, message)
        await db.commit()
    except (IntegrityError, DataError):
        await db.rollback()
        reason = "The answers could not be saved"
        checkin_id = await db.scalar(select(Checkin.id).where(Checkin.id == message.checkin_id))
        await _reject(db, checkin_id, message, reason)
        await db.commit()
    await queue_state.remove_pending(message.checkin_id, str(message.submission_id))
    return reason


async def _check_and_save(db: AsyncSession, message: AnswerMessage) -> str | None:
    checkin = await db.scalar(select(Checkin).where(Checkin.id == message.checkin_id).with_for_update())
    existing = await db.get(Submission, message.submission_id)
    if existing and (existing.checkin_id, existing.received_at) == (message.checkin_id, message.received_at):
        return None
    reason = await _problem(db, checkin, existing, message)
    if reason:
        await _reject(db, checkin.id if checkin else None, message, reason)
    else:
        await _save(db, message)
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
    if checkin.closed_at is not None and message.received_at > checkin.closed_at:
        return "The check-in was already closed"
    invalid = await invalid_answer(db, checkin.id, message.answers)
    if invalid:
        return invalid
    size = await class_size(db, checkin.class_id)
    if await answer_count(db, checkin.id) >= size:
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


async def _reject(db: AsyncSession, checkin_id: int | None, message: AnswerMessage | None, reason: str) -> None:
    await db.execute(
        insert(RejectedSubmission)
        .values(
            checkin_id=checkin_id,
            submission_id=message.submission_id if message else None,
            received_at=message.received_at if message else None,
            reason=reason,
            rejected_at=datetime.now(timezone.utc),
        )
        .on_conflict_do_nothing(index_elements=["submission_id", "received_at"])
    )
