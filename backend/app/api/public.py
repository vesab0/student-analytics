"""Endpoints for students. No login: the link's token is the only key."""

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.limits import limit_help, limit_public
from app.core import kafka
from app.db import queue_state
from app.db.session import get_db
from app.models import (
    Benchmark,
    Checkin,
    CheckinQuestion,
    Classroom,
    FollowUp,
    FollowUpAnswer,
    HelpRequest,
    ImportRun,
    Question,
    QuestionOption,
    Submission,
)
from app.schemas.answers import AnswerMessage
from app.schemas.public import (
    FOCUS,
    FollowUpAnswerIn,
    FollowUpOut,
    HelpIn,
    SubmitIn,
    SurveyOut,
    SurveyQuestion,
)

router = APIRouter(prefix="/public", tags=["student"], dependencies=[Depends(limit_public)])

BAD_LINK = "This link does not work. Ask your teacher for a new one."


def bad_link() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, BAD_LINK)


async def shown_checkin(db: AsyncSession, token: str) -> Checkin:
    """A check-in is visible to students once it has been opened."""
    query = select(Checkin).where(Checkin.public_token == token, Checkin.status != "draft")
    checkin = await db.scalar(query)
    if checkin is None:
        raise bad_link()
    return checkin


@router.get("/survey/{token}", response_model=SurveyOut)
async def get_survey(token: str, db: AsyncSession = Depends(get_db)):
    checkin = await shown_checkin(db, token)
    questions = (
        await db.scalars(
            select(Question)
            .join(CheckinQuestion, CheckinQuestion.question_id == Question.id)
            .where(CheckinQuestion.checkin_id == checkin.id)
            .order_by(CheckinQuestion.position)
        )
    ).all()

    run_id = await db.scalar(
        select(ImportRun.id)
        .where(ImportRun.status == "done", ImportRun.is_test.is_(False))
        .order_by(ImportRun.id.desc())
        .limit(1)
    )
    world: dict[int, dict[int, float]] = {}
    if run_id is not None:
        rows = await db.execute(
            select(Benchmark.question_id, Benchmark.option_code, Benchmark.share).where(
                Benchmark.import_run_id == run_id,
                Benchmark.population == "world",
                Benchmark.question_id.in_([q.id for q in questions]),
            )
        )
        for question_id, code, share in rows:
            world.setdefault(question_id, {})[code] = share

    return SurveyOut(
        title=checkin.title,
        open=checkin.status == "open",
        questions=[
            SurveyQuestion(
                id=q.id,
                topic=q.topic,
                text=q.text,
                options=[{"code": o.code, "label": o.label} for o in q.options],
                world=world.get(q.id),
            )
            for q in questions
        ],
    )


@router.post("/survey/{token}/answers", status_code=status.HTTP_202_ACCEPTED)
async def submit_answers(token: str, body: SubmitIn, db: AsyncSession = Depends(get_db)):
    """Checks the answers and puts them on the queue. The consumer checks again and saves them."""
    checkin = await shown_checkin(db, token)
    if checkin.status == "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "This check-in is closed")

    # The same browser sending twice is not an error
    existing = await db.get(Submission, body.id)
    if existing is not None:
        if existing.checkin_id != checkin.id:
            raise HTTPException(status.HTTP_409_CONFLICT, "This answer ID is already used")
        return Response(status_code=status.HTTP_202_ACCEPTED)

    asked = set(
        await db.scalars(select(CheckinQuestion.question_id).where(CheckinQuestion.checkin_id == checkin.id))
    )
    for question_id in body.answers:
        if question_id not in asked:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Question {question_id} is not in this check-in")
    valid = set(
        (
            await db.execute(
                select(QuestionOption.question_id, QuestionOption.code).where(
                    QuestionOption.question_id.in_(list(body.answers))
                )
            )
        ).tuples()
    )
    for question_id, code in body.answers.items():
        if (question_id, code) not in valid:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"Answer {code} does not exist for question {question_id}"
            )

    # Tell the student now if the class is full. Answers still on the queue take places too.
    size = await db.scalar(select(Classroom.size).where(Classroom.id == checkin.class_id))
    saved = await db.scalars(select(Submission.id).where(Submission.checkin_id == checkin.id))
    taken = {str(i) for i in saved} | await queue_state.pending(checkin.id)
    if len(taken - {str(body.id)}) >= size:
        raise HTTPException(status.HTTP_409_CONFLICT, f"The class already has {size} answers")

    message = AnswerMessage(
        submission_id=body.id,
        checkin_id=checkin.id,
        source="live",
        received_at=datetime.now(timezone.utc),
        answers=body.answers,
    )
    # Marked before publishing, because the consumer may be quicker than the next line
    await queue_state.add_pending(checkin.id, str(body.id))
    try:
        await kafka.publish(str(checkin.id), message.model_dump_json().encode())
    except kafka.QueueUnavailable:
        await queue_state.remove_pending(checkin.id, str(body.id))
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "We could not confirm that your answers were sent. Press send again, they will only be counted once.")
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post(
    "/survey/{token}/help", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(limit_help)]
)
async def ask_for_help(token: str, body: HelpIn, db: AsyncSession = Depends(get_db)):
    """Linked to the class only, never to a submission, so it cannot reveal someone's answers."""
    checkin = await shown_checkin(db, token)
    db.add(HelpRequest(class_id=checkin.class_id, name=body.name, topic=body.topic, message=body.message))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- follow-up question ----------


async def get_follow_up(db: AsyncSession, token: str, lock: bool = False) -> FollowUp:
    query = select(FollowUp).where(FollowUp.public_token == token)
    if lock:
        query = query.with_for_update()
    found = await db.scalar(query)
    if found is None:
        raise bad_link()
    return found


@router.get("/follow-up/{token}", response_model=FollowUpOut)
async def show_follow_up(token: str, db: AsyncSession = Depends(get_db)):
    found = await get_follow_up(db, token)
    return FollowUpOut(open=found.status == "open", **FOCUS[found.focus])


@router.post("/follow-up/{token}/answers", status_code=status.HTTP_204_NO_CONTENT)
async def answer_follow_up(token: str, body: FollowUpAnswerIn, db: AsyncSession = Depends(get_db)):
    found = await get_follow_up(db, token, lock=True)
    if found.status == "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "This question is closed")
    if body.option >= len(FOCUS[found.focus]["options"]):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Choose one of the answers")
    if await db.get(FollowUpAnswer, body.id) is not None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    size = await db.scalar(
        select(Classroom.size).join(Checkin, Checkin.class_id == Classroom.id).where(Checkin.id == found.checkin_id)
    )
    given = await db.scalar(
        select(func.count()).select_from(FollowUpAnswer).where(FollowUpAnswer.follow_up_id == found.id)
    )
    if given >= size:
        raise HTTPException(status.HTTP_409_CONFLICT, "Everyone in this class has already answered")
    db.add(FollowUpAnswer(id=body.id, follow_up_id=found.id, option=body.option, source="live"))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
