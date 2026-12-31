from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis import report as calc
from app.models import CheckinQuestion, ImportRun, Question


async def asked_questions(db: AsyncSession, checkin_id: int) -> Sequence[Question]:
    rows = await db.scalars(
        select(Question)
        .join(CheckinQuestion, CheckinQuestion.question_id == Question.id)
        .where(CheckinQuestion.checkin_id == checkin_id)
        .order_by(CheckinQuestion.position)
    )
    return rows.all()


def question_info(question: Question) -> calc.QuestionInfo:
    return calc.QuestionInfo(
        code=question.pisa_code,
        topic=question.topic,
        measure=question.measure,
        worse_when=question.worse_when,
        options=[(o.code, o.label) for o in question.options],
        counted={o.code for o in question.options if o.counted},
    )


async def latest_import(db: AsyncSession) -> int | None:
    return await db.scalar(
        select(ImportRun.id)
        .where(ImportRun.status == "done", ImportRun.is_test.is_(False))
        .order_by(ImportRun.id.desc())
        .limit(1)
    )
