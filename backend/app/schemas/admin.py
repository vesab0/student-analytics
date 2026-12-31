from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, model_validator

from app.schemas.teacher import OptionOut
from app.schemas.text import required_text


class Patch(BaseModel):
    @model_validator(mode="after")
    def _has_change(self):
        if not self.model_dump(exclude_none=True):
            raise ValueError("Nothing to change")
        return self


class UserPatch(Patch):
    role: Literal["teacher", "admin"] | None = None
    is_active: bool | None = None


class InviteCreate(BaseModel):
    email: EmailStr
    role: Literal["teacher", "admin"]


class AdminQuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pisa_code: str
    topic: str
    text: str
    measure: str
    active: bool
    in_template: bool
    options: list[OptionOut]


class QuestionPatch(Patch):
    text: Annotated[
        str, required_text("The question text cannot be empty", 500, "Keep the question under 500 characters")
    ] | None = None
    active: bool | None = None


class RejectedRowOut(BaseModel):
    row_number: int
    reason: str


class ImportRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    label: str
    is_test: bool
    status: str
    started_at: datetime
    finished_at: datetime | None
    rows_read: int
    rows_saved: int
    rows_rejected: int
    answers_saved: int
    issues: list[dict]
    error: str | None
    rejected: list[RejectedRowOut] = []
