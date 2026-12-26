from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis import report as calc
from app.models import Question, Submission, SubmissionAnswer


async def answers_of(db: AsyncSession, checkin_id: int) -> list[calc.Answers]:
    """One dictionary per student. Nothing says who they are, and the order means nothing."""
    rows = await db.execute(
        select(SubmissionAnswer.submission_id, Question.pisa_code, SubmissionAnswer.option_code)
        .join(Submission, Submission.id == SubmissionAnswer.submission_id)
        .join(Question, Question.id == SubmissionAnswer.question_id)
        .where(Submission.checkin_id == checkin_id)
    )
    students: dict = {}
    for submission_id, code, option in rows:
        students.setdefault(submission_id, {})[code] = option
    return list(students.values())
