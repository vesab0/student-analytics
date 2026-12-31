from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _text(empty: str, limit: int, too_long: str):
    def check(value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError(empty)
        if len(value) > limit:
            raise ValueError(too_long)
        return value

    return check


class ClassIn(BaseModel):
    name: str
    grade: int | None = None
    size: int = Field(description="Results need at least 5 answers")

    _name = field_validator("name")(_text("Give the class a name", 100, "Keep the class name under 100 characters"))

    @field_validator("grade")
    @classmethod
    def _grade(cls, value: int | None) -> int | None:
        if value is not None and not 1 <= value <= 12:
            raise ValueError("The grade must be between 1 and 12")
        return value

    @field_validator("size")
    @classmethod
    def _size(cls, value: int) -> int:
        if not 5 <= value <= 60:
            raise ValueError("Class size must be between 5 and 60. Results need at least 5 answers.")
        return value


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
    title: str
    class_id: int
    question_ids: list[int]

    _title = field_validator("title")(_text("Give the check-in a title", 200, "Keep the title under 200 characters"))

    @field_validator("question_ids")
    @classmethod
    def _questions(cls, ids: list[int]) -> list[int]:
        if not 10 <= len(ids) <= 12:
            raise ValueError("Choose 10 to 12 questions")
        if len(set(ids)) != len(ids):
            raise ValueError("Choose each question only once")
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
    text: str
    question_id: int | None = None
    goal: int | None = None
    due_date: date

    _plan = field_validator("text")(_text("Write what you will do", 1000, "Keep the plan under 1000 characters"))

    @field_validator("goal")
    @classmethod
    def _goal(cls, value: int | None) -> int | None:
        if value is not None and not 0 <= value <= 100:
            raise ValueError("The goal must be a whole number from 0 to 100")
        return value

    @field_validator("due_date", mode="before")
    @classmethod
    def _due_date(cls, value: object) -> object:
        if not value:
            raise ValueError("Choose a date")
        return value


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
