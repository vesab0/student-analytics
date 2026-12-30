from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.schemas.teacher import OptionOut


class UserPatch(BaseModel):
    role: Literal["teacher", "admin"] | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def _something(self):
        if self.role is None and self.is_active is None:
            raise ValueError("Nothing to change")
        return self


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


class QuestionPatch(BaseModel):
    text: str | None = Field(default=None, max_length=500)
    active: bool | None = None

    @field_validator("text")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("The question text cannot be empty")
        return value

    @model_validator(mode="after")
    def _something(self):
        if self.text is None and self.active is None:
            raise ValueError("Nothing to change")
        return self


class RejectedRowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    row_number: int
    reason: str


class ImportRunOut(BaseModel):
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
    rejected: list[RejectedRowOut]
