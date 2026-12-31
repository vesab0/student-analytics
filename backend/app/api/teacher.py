import secrets
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis import report as calc
from app.api.deps import require_role
from app.db.answers import answers_of
from app.db.questions import question_info
from app.db.session import get_db
from app.models import ActionPlan, Checkin, CheckinQuestion, Classroom, HelpRequest, Question, Submission, User
from app.schemas.teacher import (
    CheckinIn,
    CheckinOut,
    ClassIn,
    ClassOut,
    HelpOut,
    HelpStatus,
    LatestResult,
    PlanIn,
    PlanOut,
    NoteIn,
    PlanStatus,
    Progress,
    QuestionOut,
)

router = APIRouter(prefix="/teacher", tags=["teacher"])

Teacher = Depends(require_role("teacher"))


def not_found(what: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")


async def own_class(db: AsyncSession, teacher: User, class_id: int) -> Classroom:
    room = await db.scalar(select(Classroom).where(Classroom.id == class_id, Classroom.teacher_id == teacher.id))
    if room is None:
        raise not_found("Class")
    return room


async def own_checkin(db: AsyncSession, teacher: User, checkin_id: int) -> tuple[Checkin, Classroom]:
    row = (
        await db.execute(
            select(Checkin, Classroom)
            .join(Classroom, Classroom.id == Checkin.class_id)
            .where(Checkin.id == checkin_id, Classroom.teacher_id == teacher.id)
        )
    ).first()
    if row is None:
        raise not_found("Check-in")
    return row[0], row[1]


async def checkins_out(db: AsyncSession, rows: list[tuple[Checkin, Classroom]]) -> list[CheckinOut]:
    # Two queries for the whole list, however long it is. The list is polled often.
    ids = [checkin.id for checkin, _ in rows]
    question_ids: dict[int, list[int]] = {i: [] for i in ids}
    asked = await db.execute(
        select(CheckinQuestion.checkin_id, CheckinQuestion.question_id)
        .where(CheckinQuestion.checkin_id.in_(ids))
        .order_by(CheckinQuestion.checkin_id, CheckinQuestion.position)
    )
    for checkin_id, question_id in asked:
        question_ids[checkin_id].append(question_id)
    counted = await db.execute(
        select(Submission.checkin_id, func.count())
        .where(Submission.checkin_id.in_(ids))
        .group_by(Submission.checkin_id)
    )
    received = dict(counted.tuples().all())
    return [
        CheckinOut(
            id=checkin.id,
            class_id=checkin.class_id,
            class_name=room.name,
            title=checkin.title,
            status=checkin.status,
            public_token=checkin.public_token,
            created_at=checkin.created_at,
            opened_at=checkin.opened_at,
            closed_at=checkin.closed_at,
            question_ids=question_ids[checkin.id],
            received=received.get(checkin.id, 0),
        )
        for checkin, room in rows
    ]


async def checkin_out(db: AsyncSession, checkin: Checkin, room: Classroom) -> CheckinOut:
    return (await checkins_out(db, [(checkin, room)]))[0]


async def save_class(db: AsyncSession, name: str) -> None:
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, f"You already have a class called {name}")


def asked(checkin_id: int, question_ids: list[int]) -> list[CheckinQuestion]:
    return [CheckinQuestion(checkin_id=checkin_id, question_id=q, position=i) for i, q in enumerate(question_ids, 1)]


async def check_questions(db: AsyncSession, ids: list[int]) -> None:
    found = set(await db.scalars(select(Question.id).where(Question.id.in_(ids), Question.active)))
    if found != set(ids):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "One of the questions is not available")


@router.get("/questions", response_model=list[QuestionOut])
async def list_questions(include_inactive: bool = False, db: AsyncSession = Depends(get_db), _: User = Teacher):
    query = select(Question).order_by(Question.id)
    if not include_inactive:
        query = query.where(Question.active)
    return (await db.scalars(query)).all()


@router.get("/classes", response_model=list[ClassOut])
async def list_classes(db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    counts = (
        select(Checkin.class_id, func.count().label("n")).group_by(Checkin.class_id).subquery()
    )
    rows = await db.execute(
        select(Classroom, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.class_id == Classroom.id)
        .where(Classroom.teacher_id == teacher.id)
        .order_by(Classroom.id)
    )
    return [ClassOut.model_validate(room).model_copy(update={"checkins": n}) for room, n in rows]


@router.post("/classes", response_model=ClassOut, status_code=status.HTTP_201_CREATED)
async def create_class(body: ClassIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    room = Classroom(teacher_id=teacher.id, **body.model_dump())
    db.add(room)
    await save_class(db, body.name)
    return room


@router.put("/classes/{class_id}", response_model=ClassOut)
async def update_class(class_id: int, body: ClassIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    room = await own_class(db, teacher, class_id)
    for key, value in body.model_dump().items():
        setattr(room, key, value)
    await save_class(db, body.name)
    return room


@router.delete("/classes/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_class(class_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    room = await own_class(db, teacher, class_id)
    if await db.scalar(select(func.count()).select_from(Checkin).where(Checkin.class_id == room.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Delete the check-ins of this class first")
    if await db.scalar(select(func.count()).select_from(HelpRequest).where(HelpRequest.class_id == room.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "This class still has help requests. Delete them first.")
    await db.delete(room)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/checkins", response_model=list[CheckinOut])
async def list_checkins(db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    rows = (
        await db.execute(
            select(Checkin, Classroom)
            .join(Classroom, Classroom.id == Checkin.class_id)
            .where(Classroom.teacher_id == teacher.id)
            .order_by(Checkin.id.desc())
        )
    ).all()
    return await checkins_out(db, rows)


@router.post("/checkins", response_model=CheckinOut, status_code=status.HTTP_201_CREATED)
async def create_checkin(body: CheckinIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    room = await own_class(db, teacher, body.class_id)
    await check_questions(db, body.question_ids)
    checkin = Checkin(class_id=room.id, title=body.title, public_token=secrets.token_urlsafe(24))
    db.add(checkin)
    await db.flush()
    db.add_all(asked(checkin.id, body.question_ids))
    await db.commit()
    await db.refresh(checkin)
    return await checkin_out(db, checkin, room)


@router.get("/checkins/{checkin_id}", response_model=CheckinOut)
async def get_checkin(checkin_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    checkin, room = await own_checkin(db, teacher, checkin_id)
    return await checkin_out(db, checkin, room)


@router.put("/checkins/{checkin_id}", response_model=CheckinOut)
async def update_checkin(
    checkin_id: int, body: CheckinIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher
):
    checkin, _ = await own_checkin(db, teacher, checkin_id)
    if checkin.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "Questions cannot change after a check-in opens")
    room = await own_class(db, teacher, body.class_id)
    await check_questions(db, body.question_ids)
    checkin.title, checkin.class_id = body.title, room.id
    await db.execute(delete(CheckinQuestion).where(CheckinQuestion.checkin_id == checkin.id))
    db.add_all(asked(checkin.id, body.question_ids))
    await db.commit()
    return await checkin_out(db, checkin, room)


async def _move(db: AsyncSession, teacher: User, checkin_id: int, before: str, after: str) -> CheckinOut:
    checkin, room = await own_checkin(db, teacher, checkin_id)
    if checkin.status != before:
        raise HTTPException(status.HTTP_409_CONFLICT, f"This check-in is already {checkin.status}")
    now = datetime.now(timezone.utc)
    checkin.status = after
    if after == "open":
        checkin.opened_at = now
    else:
        checkin.closed_at = now
    await db.commit()
    return await checkin_out(db, checkin, room)


@router.post("/checkins/{checkin_id}/open", response_model=CheckinOut)
async def open_checkin(checkin_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    return await _move(db, teacher, checkin_id, "draft", "open")


@router.post("/checkins/{checkin_id}/close", response_model=CheckinOut)
async def close_checkin(checkin_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    return await _move(db, teacher, checkin_id, "open", "closed")


@router.delete("/checkins/{checkin_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_checkin(checkin_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    checkin, _ = await own_checkin(db, teacher, checkin_id)
    await db.delete(checkin)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def check_plan(db: AsyncSession, checkin: Checkin, body: PlanIn) -> None:
    no_goal = HTTPException(
        status.HTTP_422_UNPROCESSABLE_ENTITY, "A goal needs a question where higher or lower is clearly better"
    )
    if body.question_id is None:
        if body.goal is not None:
            raise no_goal
        return
    in_checkin = await db.scalar(
        select(CheckinQuestion.question_id).where(
            CheckinQuestion.checkin_id == checkin.id, CheckinQuestion.question_id == body.question_id
        )
    )
    if in_checkin is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "That question is not in this check-in")
    if body.goal is None:
        return
    if await db.scalar(select(Question.worse_when).where(Question.id == body.question_id)) is None:
        raise no_goal


def progress(
    info: calc.QuestionInfo, goal: int, current: list[calc.Answers], later: list[tuple[str, list[calc.Answers]]]
) -> Progress | None:
    n, _, start = calc.share(info, current)
    if n < calc.MIN_ANSWERS:
        return None
    for title, answers in later:
        n, hits, pct = calc.share(info, answers)
        if n >= calc.MIN_ANSWERS:
            low, high = calc.margin(hits, n)
            reached = pct <= goal if info.worse_when == "high" else pct >= goal
            latest = LatestResult(title=title, pct=pct, reached=reached, unsure=low <= start <= high)
            return Progress(start=start, latest=latest)
    return Progress(start=start, latest=None)


async def later_answers(db: AsyncSession, checkin: Checkin) -> list[tuple[str, list[calc.Answers]]]:
    later = await db.scalars(
        select(Checkin)
        .where(Checkin.class_id == checkin.class_id, Checkin.id > checkin.id)
        .order_by(Checkin.id.desc())
    )
    return [(other.title, await answers_of(db, other.id)) for other in later.all()]


async def own_plan(db: AsyncSession, teacher: User, plan_id: int) -> tuple[ActionPlan, Checkin]:
    plan = await db.get(ActionPlan, plan_id)
    if plan is None:
        raise not_found("Action plan")
    checkin, _ = await own_checkin(db, teacher, plan.checkin_id)
    return plan, checkin


@router.get("/checkins/{checkin_id}/plans", response_model=list[PlanOut])
async def list_plans(checkin_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    checkin, _ = await own_checkin(db, teacher, checkin_id)
    query = select(ActionPlan).where(ActionPlan.checkin_id == checkin_id).order_by(ActionPlan.id)
    plans = (await db.scalars(query)).all()
    tracked = [plan for plan in plans if plan.goal is not None and plan.question_id is not None]
    if not tracked:
        return [PlanOut.model_validate(plan) for plan in plans]
    questions = await db.scalars(select(Question).where(Question.id.in_({plan.question_id for plan in tracked})))
    infos = {q.id: question_info(q) for q in questions}
    current, later = await answers_of(db, checkin.id), await later_answers(db, checkin)
    found = {plan.id: progress(infos[plan.question_id], plan.goal, current, later) for plan in tracked}
    return [PlanOut.model_validate(plan).model_copy(update={"progress": found.get(plan.id)}) for plan in plans]


@router.post("/checkins/{checkin_id}/plans", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
async def create_plan(checkin_id: int, body: PlanIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    checkin, _ = await own_checkin(db, teacher, checkin_id)
    await check_plan(db, checkin, body)
    plan = ActionPlan(checkin_id=checkin.id, **body.model_dump())
    db.add(plan)
    await db.commit()
    return plan


@router.put("/plans/{plan_id}", response_model=PlanOut)
async def update_plan(plan_id: int, body: PlanIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    plan, checkin = await own_plan(db, teacher, plan_id)
    await check_plan(db, checkin, body)
    for key, value in body.model_dump().items():
        setattr(plan, key, value)
    await db.commit()
    return plan


@router.patch("/plans/{plan_id}", response_model=PlanOut)
async def set_plan_status(plan_id: int, body: PlanStatus, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    plan, _ = await own_plan(db, teacher, plan_id)
    plan.status = body.status
    await db.commit()
    return plan


@router.put("/plans/{plan_id}/note", response_model=PlanOut)
async def set_plan_note(plan_id: int, body: NoteIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    plan, _ = await own_plan(db, teacher, plan_id)
    plan.note = body.note.strip()
    await db.commit()
    return plan


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_plan(plan_id: int, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    plan, _ = await own_plan(db, teacher, plan_id)
    await db.delete(plan)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def own_help(db: AsyncSession, teacher: User, request_id: uuid.UUID) -> tuple[HelpRequest, Classroom]:
    row = (
        await db.execute(
            select(HelpRequest, Classroom)
            .join(Classroom, Classroom.id == HelpRequest.class_id)
            .where(HelpRequest.id == request_id, Classroom.teacher_id == teacher.id)
        )
    ).first()
    if row is None:
        raise not_found("Request")
    return row[0], row[1]


def help_out(request: HelpRequest, room: Classroom) -> HelpOut:
    return HelpOut(
        id=str(request.id),
        class_id=room.id,
        class_name=room.name,
        name=request.name,
        topic=request.topic,
        message=request.message,
        requested_on=request.requested_on,
        status=request.status,
        note=request.note,
    )


@router.get("/help", response_model=list[HelpOut])
async def list_help(db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    rows = (
        await db.execute(
            select(HelpRequest, Classroom)
            .join(Classroom, Classroom.id == HelpRequest.class_id)
            .where(Classroom.teacher_id == teacher.id)
        )
    ).all()
    order = {"new": 0, "talked": 1, "done": 2}
    return sorted((help_out(h, c) for h, c in rows), key=lambda h: (order[h.status], h.name.lower()))


@router.patch("/help/{request_id}", response_model=HelpOut)
async def set_help_status(
    request_id: uuid.UUID, body: HelpStatus, db: AsyncSession = Depends(get_db), teacher: User = Teacher
):
    request, room = await own_help(db, teacher, request_id)
    request.status = body.status
    await db.commit()
    return help_out(request, room)


@router.put("/help/{request_id}/note", response_model=HelpOut)
async def set_help_note(
    request_id: uuid.UUID, body: NoteIn, db: AsyncSession = Depends(get_db), teacher: User = Teacher
):
    request, room = await own_help(db, teacher, request_id)
    request.note = body.note.strip()
    await db.commit()
    return help_out(request, room)


@router.delete("/help/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_help(request_id: uuid.UUID, db: AsyncSession = Depends(get_db), teacher: User = Teacher):
    request, _ = await own_help(db, teacher, request_id)
    await db.delete(request)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
