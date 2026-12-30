import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.limits import limit_help, limit_public
from app.core import kafka
from app.db import queue_state, survey_cache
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
    FollowUpAnswerIn,
    FollowUpOut,
    HelpIn,
    SubmitIn,
    SurveyOut,
    SurveyQuestion,
)

router = APIRouter(prefix="/public", tags=["student"], dependencies=[Depends(limit_public)])

BAD_LINK = "This link does not work. Ask your teacher for a new one."
QUESTIONS = TypeAdapter(list[SurveyQuestion])


def bad_link() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, BAD_LINK)


async def shown_checkin(db: AsyncSession, token: str) -> Checkin:
    query = select(Checkin).where(Checkin.public_token == token, Checkin.status != "draft")
    checkin = await db.scalar(query)
    if checkin is None:
        raise bad_link()
    return checkin


async def survey_questions(db: AsyncSession, checkin_id: int, run_id: int | None) -> list[SurveyQuestion]:
    questions = (
        await db.scalars(
            select(Question)
            .join(CheckinQuestion, CheckinQuestion.question_id == Question.id)
            .where(CheckinQuestion.checkin_id == checkin_id)
            .order_by(CheckinQuestion.position)
        )
    ).all()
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

    return [
        SurveyQuestion(
            id=q.id,
            topic=q.topic,
            text=q.text,
            options=[{"code": o.code, "label": o.label} for o in q.options],
            world=world.get(q.id),
        )
        for q in questions
    ]


@router.get("/survey/{token}", response_model=SurveyOut)
async def get_survey(token: str, db: AsyncSession = Depends(get_db)):
    # The link and the open/closed status are always read from the database.
    checkin = await shown_checkin(db, token)
    run_id = await db.scalar(
        select(ImportRun.id)
        .where(ImportRun.status == "done", ImportRun.is_test.is_(False))
        .order_by(ImportRun.id.desc())
        .limit(1)
    )
    cached = await survey_cache.get(checkin.id, run_id)
    if cached is not None:
        questions = QUESTIONS.validate_json(cached)
    else:
        questions = await survey_questions(db, checkin.id, run_id)
        await survey_cache.put(checkin.id, run_id, QUESTIONS.dump_json(questions))
    return SurveyOut(title=checkin.title, open=checkin.status == "open", questions=questions)


@router.post("/survey/{token}/answers", status_code=status.HTTP_202_ACCEPTED)
async def submit_answers(token: str, body: SubmitIn, db: AsyncSession = Depends(get_db)):
    checkin = await shown_checkin(db, token)
    if checkin.status == "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "This check-in is closed")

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
    checkin = await shown_checkin(db, token)
    db.add(HelpRequest(class_id=checkin.class_id, name=body.name, topic=body.topic, message=body.message))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def follow_ups_of(db: AsyncSession, checkin_id: int, lock: bool = False) -> dict[int, FollowUp]:
    query = select(FollowUp).where(FollowUp.checkin_id == checkin_id).order_by(FollowUp.id)
    if lock:
        query = query.with_for_update()
    return {f.id: f for f in await db.scalars(query)}


@router.get("/follow-up/{token}", response_model=FollowUpOut)
async def show_follow_up(token: str, db: AsyncSession = Depends(get_db)):
    checkin = await shown_checkin(db, token)
    asked = await follow_ups_of(db, checkin.id)
    questions = [{"id": f.id, "ask": f.ask, "suggestions": f.suggestions} for f in asked.values() if f.status == "open"]
    return FollowUpOut(open=bool(questions), questions=questions)


@router.post("/follow-up/{token}/answers", status_code=status.HTTP_204_NO_CONTENT)
async def answer_follow_up(token: str, body: FollowUpAnswerIn, db: AsyncSession = Depends(get_db)):
    checkin = await shown_checkin(db, token)
    asked = await follow_ups_of(db, checkin.id, lock=True)
    size = await db.scalar(select(Classroom.size).where(Classroom.id == checkin.class_id))

    for follow_up_id, text in body.answers.items():
        found = asked.get(follow_up_id)
        if found is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "That question was not asked")
        if found.status == "closed":
            raise HTTPException(status.HTTP_409_CONFLICT, "This question is closed")
        # A separate ID per question, so one student's answers cannot be linked to each other.
        answer_id = uuid.uuid5(body.id, str(follow_up_id))
        if await db.get(FollowUpAnswer, answer_id) is not None:
            continue
        given = await db.scalar(
            select(func.count()).select_from(FollowUpAnswer).where(FollowUpAnswer.follow_up_id == follow_up_id)
        )
        if given >= size:
            raise HTTPException(status.HTTP_409_CONFLICT, "Everyone in this class has already answered")
        db.add(FollowUpAnswer(id=answer_id, follow_up_id=follow_up_id, text=text, source="live"))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
