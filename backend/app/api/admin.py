from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.db.session import get_db
from app.models import ImportRun, Question, RejectedRow, User
from app.schemas.admin import AdminQuestionOut, ImportRunOut, QuestionPatch, UserPatch
from app.schemas.user import UserOut

router = APIRouter(prefix="/admin", tags=["admin"])

Admin = Depends(require_role("admin"))

REJECTED_SHOWN = 100


# ---------- users ----------


@router.get("/users", response_model=list[UserOut])
async def list_users(db: AsyncSession = Depends(get_db), _: User = Admin):
    return (await db.scalars(select(User).order_by(User.id))).all()


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(user_id: int, body: UserPatch, db: AsyncSession = Depends(get_db), admin: User = Admin):
    # An admin cannot lock themselves out, so at least one admin always remains
    if user_id == admin.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot change your own account")
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(user, key, value)
    await db.commit()
    return user


# ---------- question bank ----------


@router.get("/questions", response_model=list[AdminQuestionOut])
async def list_questions(db: AsyncSession = Depends(get_db), _: User = Admin):
    """Every question, including switched-off ones."""
    return (await db.scalars(select(Question).order_by(Question.id))).all()


@router.patch("/questions/{question_id}", response_model=AdminQuestionOut)
async def update_question(
    question_id: int, body: QuestionPatch, db: AsyncSession = Depends(get_db), _: User = Admin
):
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(question, key, value)
    await db.commit()
    await db.refresh(question, ["options"])
    return question


# ---------- import reports ----------


@router.get("/imports", response_model=list[ImportRunOut])
async def list_imports(db: AsyncSession = Depends(get_db), _: User = Admin):
    runs = (await db.scalars(select(ImportRun).order_by(ImportRun.id.desc()))).all()
    out = []
    for run in runs:
        rows = (
            await db.scalars(
                select(RejectedRow)
                .where(RejectedRow.import_run_id == run.id)
                .order_by(RejectedRow.row_number)
                .limit(REJECTED_SHOWN)
            )
        ).all()
        out.append(
            ImportRunOut(
                id=run.id,
                label=run.label,
                is_test=run.is_test,
                status=run.status,
                started_at=run.started_at,
                finished_at=run.finished_at,
                rows_read=run.rows_read,
                rows_saved=run.rows_saved,
                rows_rejected=run.rows_rejected,
                answers_saved=run.answers_saved,
                issues=run.issues,
                rejected=rows,
            )
        )
    return out
