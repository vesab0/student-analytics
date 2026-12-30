from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _strip(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("must not be empty")
    return value


class ClassIn(BaseModel):
    name: str = Field(max_length=100)
    grade: int | None = Field(default=None, ge=1, le=12)
    size: int = Field(ge=5, le=60, description="Results need at least 5 answers")

    _name = field_validator("name")(_strip)


class ClassOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    grade: int | None
    size: int
    checkins: int = 0


class OptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: int
    label: str


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pisa_code: str
    topic: str
    text: str
    in_template: bool
    active: bool
    options: list[OptionOut]


class CheckinIn(BaseModel):
    title: str = Field(max_length=200)
    class_id: int
    question_ids: list[int] = Field(min_length=10, max_length=12)

    _title = field_validator("title")(_strip)

    @field_validator("question_ids")
    @classmethod
    def _unique(cls, ids: list[int]) -> list[int]:
        if len(set(ids)) != len(ids):
            raise ValueError("questions must be different")
        return ids


class CheckinOut(BaseModel):
    id: int
    class_id: int
    class_name: str
    title: str
    status: Literal["draft", "open", "closed"]
    public_token: str
    created_at: datetime
    opened_at: datetime | None
    closed_at: datetime | None
    question_ids: list[int]
    received: int


class PlanIn(BaseModel):
    text: str = Field(max_length=1000)
    question_id: int | None = None
    goal: int | None = Field(default=None, ge=0, le=100)
    due_date: date

    _text = field_validator("text")(_strip)


class LatestResult(BaseModel):
    title: str
    pct: float
    reached: bool
    unsure: bool


class Progress(BaseModel):
    start: float
    latest: LatestResult | None


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    checkin_id: int
    question_id: int | None
    text: str
    goal: int | None
    due_date: date
    status: Literal["open", "done"]
    note: str
    progress: Progress | None = None


class PlanStatus(BaseModel):
    status: Literal["open", "done"]


class NoteIn(BaseModel):
    note: str = Field(max_length=2000)


class HelpOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    class_id: int
    class_name: str
    name: str
    topic: str
    message: str | None
    requested_on: date
    status: Literal["new", "talked", "done"]
    note: str


class HelpStatus(BaseModel):
    status: Literal["new", "talked", "done"]
