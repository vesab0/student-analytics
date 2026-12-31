import asyncio
import logging
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_role
from app.core.config import settings
from app.core.email import EmailError, send_email
from app.core.invite_email import invite_email
from app.core.security import create_invite_token
from app.db import survey_cache
from app.db.session import get_db
from app.models import ImportRun, Question, RejectedRow, User
from app.schemas.admin import AdminQuestionOut, ImportRunOut, InviteCreate, QuestionPatch, RejectedRowOut, UserPatch
from app.schemas.user import UserOut

router = APIRouter(prefix="/admin", tags=["admin"])
logger = logging.getLogger(__name__)

Admin = Depends(require_role("admin"))

REJECTED_SHOWN = 100
TEST_SOURCE = "test"
TEST_LABEL = "Test file with deliberate errors"


@router.get("/users", response_model=list[UserOut])
async def list_users(db: AsyncSession = Depends(get_db), _: User = Admin):
    return (await db.scalars(select(User).order_by(User.id))).all()


@router.patch("/users/{user_id}", response_model=UserOut)
async def update_user(user_id: int, body: UserPatch, db: AsyncSession = Depends(get_db), admin: User = Admin):
    if user_id == admin.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "You cannot change your own account")
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(user, key, value)
    await db.commit()
    return user


@router.post("/invites", status_code=status.HTTP_204_NO_CONTENT)
async def invite_user(body: InviteCreate, db: AsyncSession = Depends(get_db), _: User = Admin):
    email = body.email.lower()
    if await db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    if not (settings.brevo_smtp_login and settings.brevo_api_key and settings.email_from):
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Invite emails are not set up on the server yet")
    await db.commit()  # do not hold a transaction open while the email is sent
    # The token is after "#", so it is never sent to a web server and stays out of access logs.
    link = f"{settings.app_url.rstrip('/')}/signup#{create_invite_token(email, body.role)}"
    text, html = invite_email(body.role, link, settings.invite_expire_days)
    try:
        await send_email(email, "You're invited to Class Check-in", text, html)
    except EmailError as error:
        logger.error("Invite email was not sent: %s", error)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "The invite email could not be sent. Try again later.")


@router.get("/questions", response_model=list[AdminQuestionOut])
async def list_questions(db: AsyncSession = Depends(get_db), _: User = Admin):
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
    await survey_cache.clear()
    await db.refresh(question, ["options"])
    return question


@router.get("/imports", response_model=list[ImportRunOut])
async def list_imports(db: AsyncSession = Depends(get_db), _: User = Admin):
    runs = await db.scalars(select(ImportRun).order_by(ImportRun.id.desc()))
    rejected = await shown_rejected_rows(db)
    return [ImportRunOut.model_validate(run).model_copy(update={"rejected": rejected[run.id]}) for run in runs]


async def shown_rejected_rows(db: AsyncSession) -> dict[int, list[RejectedRowOut]]:
    place = func.row_number().over(partition_by=RejectedRow.import_run_id, order_by=RejectedRow.row_number)
    numbered = select(RejectedRow.import_run_id, RejectedRow.row_number, RejectedRow.reason, place.label("place"))
    shown = numbered.subquery()
    rows = await db.execute(
        select(shown.c.import_run_id, shown.c.row_number, shown.c.reason)
        .where(shown.c.place <= REJECTED_SHOWN)
        .order_by(shown.c.import_run_id, shown.c.row_number)
    )
    found: dict[int, list[RejectedRowOut]] = defaultdict(list)
    for run_id, row_number, reason in rows:
        found[run_id].append(RejectedRowOut(row_number=row_number, reason=reason))
    return found


async def refuse_if_importing(db: AsyncSession) -> None:
    waiting = select(ImportRun.id).where(ImportRun.source.is_not(None), ImportRun.status.in_(["queued", "running"]))
    if await db.scalar(waiting.limit(1)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Another import is still running")


async def save_upload(request: Request, target: Path) -> None:
    size = 0
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("wb") as file:
            async for chunk in request.stream():
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "The file is too large")
                await asyncio.to_thread(file.write, chunk)
        if size == 0:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The file is empty")
    except BaseException:
        target.unlink(missing_ok=True)
        raise


@router.post("/imports", status_code=status.HTTP_202_ACCEPTED)
async def upload_import(
    request: Request,
    filename: str = Query(max_length=200),
    db: AsyncSession = Depends(get_db),
    _: User = Admin,
):
    if not filename.lower().endswith(".sav"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose an SPSS .sav file")
    await refuse_if_importing(db)
    await db.commit()  # do not hold a transaction open during a long upload
    source = f"{uuid4().hex}.sav"
    await save_upload(request, Path(settings.upload_dir) / source)
    db.add(ImportRun(label=filename, source=source, status="queued"))
    await db.commit()
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.post("/imports/test", status_code=status.HTTP_202_ACCEPTED)
async def test_import(db: AsyncSession = Depends(get_db), _: User = Admin):
    await refuse_if_importing(db)
    db.add(ImportRun(label=TEST_LABEL, is_test=True, source=TEST_SOURCE, status="queued"))
    await db.commit()
    return Response(status_code=status.HTTP_202_ACCEPTED)
