import json
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.db.session import SessionLocal
from app.models import Checkin, Classroom, Question, QuestionOption, Submission, SubmissionAnswer, User
from app.scripts import create_admin, seed_questions


@pytest.fixture
async def db():
    """A session whose changes are never saved."""
    async with SessionLocal() as session:
        yield session
        await session.rollback()


@pytest.fixture
async def bank():
    await seed_questions.main()


async def add(db, row):
    db.add(row)
    await db.flush()
    return row


async def new_class(db, **values):
    teacher = await add(db, User(email=f"{uuid.uuid4().hex}@example.com", hashed_password="x"))
    return await add(db, Classroom(**{"teacher_id": teacher.id, "name": "10-A", "size": 25, **values}))


async def new_checkin(db, **values):
    room = await new_class(db)
    return await add(db, Checkin(**{"class_id": room.id, "title": "Test", "public_token": uuid.uuid4().hex, **values}))


async def test_question_bank_is_complete(db, bank):
    expected = json.loads(seed_questions.QUESTIONS.read_text(encoding="utf-8"))
    codes = [q["pisa_code"] for q in expected]
    assert len(codes) == len(set(codes)) == 24
    stored = (await db.execute(select(Question).where(Question.pisa_code.in_(codes)))).scalars().all()
    assert len(stored) == 24
    assert sum(q.in_template for q in stored) == 12
    options = (await db.execute(select(func.count()).select_from(QuestionOption))).scalar_one()
    assert options == sum(len(q["options"]) for q in expected)
    # Bullying questions are sensitive, so the ready-made check-in must not include them
    assert not any(q.in_template for q in stored if q.topic == "Bullying")


async def test_seeding_again_keeps_admin_edits(bank):
    code = "ST062Q01TA"
    async with SessionLocal() as db:
        original = (await db.execute(select(Question.text).where(Question.pisa_code == code))).scalar_one()
        await db.execute(update(Question).where(Question.pisa_code == code).values(text="Edited"))
        await db.commit()
    try:
        await seed_questions.main()
        async with SessionLocal() as db:
            assert (await db.execute(select(Question.text).where(Question.pisa_code == code))).scalar_one() == "Edited"
            assert (await db.execute(select(func.count()).select_from(Question))).scalar_one() == 24
    finally:
        async with SessionLocal() as db:
            await db.execute(update(Question).where(Question.pisa_code == code).values(text=original))
            await db.commit()


async def test_class_size_must_be_positive(db):
    with pytest.raises(IntegrityError, match="ck_classes_size"):
        await new_class(db, size=0)


async def test_open_checkin_needs_an_opening_date(db):
    with pytest.raises(IntegrityError, match="ck_checkins_dates"):
        await new_checkin(db, status="open")


async def test_answer_must_be_an_option_of_its_question(db, bank):
    checkin = await new_checkin(db)
    question = (await db.execute(select(Question).where(Question.pisa_code == "ST062Q01TA"))).scalar_one()
    submission = await add(
        db, Submission(id=uuid.uuid4(), checkin_id=checkin.id, source="live", received_at=datetime.now(timezone.utc))
    )
    await add(db, SubmissionAnswer(submission_id=submission.id, question_id=question.id, option_code=4))
    other = (await db.execute(select(Question).where(Question.pisa_code == "ST062Q02TA"))).scalar_one()
    with pytest.raises(IntegrityError, match="question_options"):
        await add(db, SubmissionAnswer(submission_id=submission.id, question_id=other.id, option_code=99))


async def test_deleting_a_checkin_deletes_its_submissions(db):
    checkin = await new_checkin(db)
    submission_id = uuid.uuid4()
    await add(
        db, Submission(id=submission_id, checkin_id=checkin.id, source="live", received_at=datetime.now(timezone.utc))
    )
    await db.delete(checkin)
    await db.flush()
    left = await db.execute(select(func.count()).select_from(Submission).where(Submission.id == submission_id))
    assert left.scalar_one() == 0


@pytest.mark.parametrize("password", [None, "", "short"])
async def test_admin_needs_a_password(monkeypatch, password):
    if password is None:
        monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    else:
        monkeypatch.setenv("ADMIN_PASSWORD", password)
    with pytest.raises(SystemExit, match="ADMIN_PASSWORD"):
        await create_admin.main()
