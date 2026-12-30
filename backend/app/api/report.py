import secrets

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis import report as calc
from app.api.teacher import Teacher, not_found, own_checkin
from app.db import queue_state, report_cache
from app.db.answers import answers_of
from app.db.session import get_db
from app.models import (
    Benchmark,
    Checkin,
    CheckinQuestion,
    FollowUp,
    FollowUpAnswer,
    ImportRun,
    Question,
    RejectedSubmission,
    Submission,
    User,
)
from app.schemas.report import FollowUpIn, FollowUpWording, FollowUpResult, Report, ReportOut, WhatIfIn, WhatIfOut

router = APIRouter(prefix="/teacher", tags=["report"])

MAX_FOLLOW_UPS = 10
NO_BENCHMARKS = "There is nothing to compare with yet. An admin needs to run the PISA import first."


async def checkin_questions(db: AsyncSession, checkin_id: int) -> dict[int, calc.QuestionInfo]:
    rows = await db.scalars(
        select(Question)
        .join(CheckinQuestion, CheckinQuestion.question_id == Question.id)
        .where(CheckinQuestion.checkin_id == checkin_id)
        .order_by(CheckinQuestion.position)
    )
    return {
        q.id: calc.QuestionInfo(
            code=q.pisa_code,
            topic=q.topic,
            measure=q.measure,
            worse_when=q.worse_when,
            options=[(o.code, o.label) for o in q.options],
            counted={o.code for o in q.options if o.counted},
        )
        for q in rows
    }


async def latest_import(db: AsyncSession) -> int | None:
    return await db.scalar(
        select(ImportRun.id)
        .where(ImportRun.status == "done", ImportRun.is_test.is_(False))
        .order_by(ImportRun.id.desc())
        .limit(1)
    )


async def benchmarks_for(db: AsyncSession, run_id: int, question_ids: list[int]) -> dict:
    rows = await db.execute(
        select(Benchmark.population, Question.pisa_code, Benchmark.option_code, Benchmark.share)
        .join(Question, Question.id == Benchmark.question_id)
        .where(Benchmark.import_run_id == run_id, Benchmark.question_id.in_(question_ids))
    )
    found: dict = {"world": {}, "kosovo": {}}
    for population, code, option, share in rows:
        found[population].setdefault(code, {})[option] = share
    return found


async def earlier_checkin(db: AsyncSession, checkin: Checkin) -> Checkin | None:
    return await db.scalar(
        select(Checkin)
        .where(Checkin.class_id == checkin.class_id, Checkin.id < checkin.id, Checkin.status != "draft")
        .order_by(Checkin.id.desc())
        .limit(1)
    )


async def answer_count(db: AsyncSession, checkin_id: int) -> int:
    return await db.scalar(select(func.count()).select_from(Submission).where(Submission.checkin_id == checkin_id))


async def build_report(db: AsyncSession, checkin: Checkin, before: Checkin | None, run_id: int) -> Report:
    subs = await answers_of(db, checkin.id)
    questions = await checkin_questions(db, checkin.id)
    benchmarks = await benchmarks_for(db, run_id, list(questions))
    previous = await answers_of(db, before.id) if before else None
    by_code = {q.code: q for q in questions.values()}
    asked = calc.model_questions(list(by_code))
    return Report(
        results=calc.results(list(questions.values()), subs, benchmarks, previous),
        risk=calc.risk(asked, subs, by_code),
        profiles=calc.profiles(asked, subs),
        previous_title=before.title if before else None,
    )


@router.get("/checkins/{checkin_id}/report", response_model=ReportOut)
async def get_report(checkin_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    checkin, _ = await own_checkin(db, teacher, checkin_id)
    received = await answer_count(db, checkin.id)
    rejected = await db.scalars(
        select(RejectedSubmission.reason)
        .where(RejectedSubmission.checkin_id == checkin.id)
        .order_by(RejectedSubmission.id)
    )
    # The queue state changes on its own, so only the report itself is cached.
    state = {
        "received": received,
        "waiting": len(await queue_state.pending(checkin.id)),
        "rejected": rejected.all(),
        "consumer_running": await queue_state.consumer_running(),
    }
    if received < calc.MIN_ANSWERS:
        return ReportOut(**state, report=None)

    run_id = await latest_import(db)
    if run_id is None:
        return ReportOut(**state, report=None, unavailable=NO_BENCHMARKS)

    before = await earlier_checkin(db, checkin)
    name = report_cache.key(
        checkin.id,
        received,
        before.id if before else None,
        await answer_count(db, before.id) if before else 0,
        run_id,
    )
    cached = await report_cache.get(name)
    if cached is not None:
        report = Report.model_validate_json(cached)
    else:
        report = await build_report(db, checkin, before, run_id)
        await report_cache.put(name, report.model_dump_json())
    return ReportOut(**state, report=report)


@router.post("/checkins/{checkin_id}/what-if", response_model=WhatIfOut)
async def what_if(checkin_id: int, body: WhatIfIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    checkin, _ = await own_checkin(db, teacher, checkin_id)
    subs = await answers_of(db, checkin.id)
    if len(subs) < calc.MIN_ANSWERS:
        raise HTTPException(status.HTTP_409_CONFLICT, "Results stay hidden until 5 students have answered")
    by_code = {q.code: q for q in (await checkin_questions(db, checkin.id)).values()}
    asked = calc.model_questions(list(by_code))
    if len(asked) < calc.MIN_MODEL_QUESTIONS:
        raise HTTPException(status.HTTP_409_CONFLICT, "This needs at least 10 questions from the ready-made set")
    return WhatIfOut(
        now=calc.estimate(asked, subs, by_code, {}), then=calc.estimate(asked, subs, by_code, body.targets)
    )


async def follow_up_out(db: AsyncSession, found: FollowUp) -> FollowUpResult:
    # Ordered by the random ID, so the order does not show who answered when.
    texts = (
        await db.scalars(
            select(FollowUpAnswer.text).where(FollowUpAnswer.follow_up_id == found.id).order_by(FollowUpAnswer.id)
        )
    ).all()
    answered = len(texts)
    results = list(texts) if answered >= calc.MIN_ANSWERS else None
    info = {
        "id": found.id,
        "checkin_id": found.checkin_id,
        "focus": found.focus,
        "ask": found.ask,
        "suggestions": found.suggestions,
        "token": await db.scalar(select(Checkin.public_token).where(Checkin.id == found.checkin_id)),
        "status": found.status,
    }
    return FollowUpResult(follow_up=info, answered=answered, results=results)


async def own_follow_up(db: AsyncSession, teacher: User, follow_up_id: int) -> FollowUp:
    found = await db.get(FollowUp, follow_up_id)
    if found is None:
        raise not_found("Question")
    await own_checkin(db, teacher, found.checkin_id)
    return found


@router.get("/checkins/{checkin_id}/follow-ups", response_model=list[FollowUpResult])
async def list_follow_ups(checkin_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    await own_checkin(db, teacher, checkin_id)
    rows = await db.scalars(select(FollowUp).where(FollowUp.checkin_id == checkin_id).order_by(FollowUp.id))
    return [await follow_up_out(db, f) for f in rows.all()]


@router.post(
    "/checkins/{checkin_id}/follow-ups", response_model=FollowUpResult, status_code=status.HTTP_201_CREATED
)
async def ask_follow_up(
    checkin_id: int, body: FollowUpIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher
):
    checkin, _ = await own_checkin(db, teacher, checkin_id)
    if checkin.status == "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "Open the check-in first")
    asked = await db.scalar(select(func.count()).select_from(FollowUp).where(FollowUp.checkin_id == checkin.id))
    if asked >= MAX_FOLLOW_UPS:
        raise HTTPException(status.HTTP_409_CONFLICT, f"You can ask at most {MAX_FOLLOW_UPS} questions")
    found = FollowUp(checkin_id=checkin.id, public_token=secrets.token_urlsafe(24), **body.model_dump())
    db.add(found)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You already asked about this")
    return await follow_up_out(db, found)


@router.put("/follow-ups/{follow_up_id}", response_model=FollowUpResult)
async def edit_follow_up(
    follow_up_id: int, body: FollowUpWording, db: AsyncSession = Depends(get_db), teacher: User = Teacher
):
    found = await own_follow_up(db, teacher, follow_up_id)
    answered = await db.scalar(
        select(func.count()).select_from(FollowUpAnswer).where(FollowUpAnswer.follow_up_id == found.id)
    )
    if answered and body.ask != found.ask:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Students have already answered this wording. Delete it and ask a new question."
        )
    found.ask, found.suggestions = body.ask, body.suggestions
    await db.commit()
    return await follow_up_out(db, found)


@router.post("/follow-ups/{follow_up_id}/close", response_model=FollowUpResult)
async def close_follow_up(follow_up_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    found = await own_follow_up(db, teacher, follow_up_id)
    found.status = "closed"
    await db.commit()
    return await follow_up_out(db, found)


@router.delete("/follow-ups/{follow_up_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_follow_up(follow_up_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    await db.delete(await own_follow_up(db, teacher, follow_up_id))
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
