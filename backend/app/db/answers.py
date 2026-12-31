from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis import report as calc
from app.models import CheckinQuestion, Classroom, Question, QuestionOption, Submission, SubmissionAnswer


async def answers_of(db: AsyncSession, checkin_id: int) -> list[calc.Answers]:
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


async def answer_count(db: AsyncSession, checkin_id: int) -> int:
    return await db.scalar(select(func.count()).select_from(Submission).where(Submission.checkin_id == checkin_id))


async def class_size(db: AsyncSession, class_id: int) -> int:
    return await db.scalar(select(Classroom.size).where(Classroom.id == class_id))


async def invalid_answer(db: AsyncSession, checkin_id: int, answers: dict[int, int]) -> str | None:
    asked = set(await db.scalars(select(CheckinQuestion.question_id).where(CheckinQuestion.checkin_id == checkin_id)))
    for question_id in answers:
        if question_id not in asked:
            return f"Question {question_id} is not in this check-in"
    rows = await db.execute(
        select(QuestionOption.question_id, QuestionOption.code).where(QuestionOption.question_id.in_(list(answers)))
    )
    valid = set(rows.tuples())
    for question_id, code in answers.items():
        if (question_id, code) not in valid:
            return f"Answer {code} does not exist for question {question_id}"
    return None
