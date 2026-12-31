import uuid
from typing import Annotated

from pydantic import BaseModel, Field, field_validator

from app.schemas.teacher import OptionOut
from app.schemas.text import required_text

HELP_TOPICS = (
    "Studying or catching up",
    "Attendance",
    "Problems with other students",
    "Something at home",
    "Something else",
)

class SurveyQuestion(BaseModel):
    id: int
    topic: str
    text: str
    options: list[OptionOut]
    world: dict[int, float] | None = None


class SurveyOut(BaseModel):
    title: str
    open: bool
    questions: list[SurveyQuestion]


class SubmitIn(BaseModel):
    id: uuid.UUID
    answers: dict[int, int] = Field(min_length=1, max_length=12)


class HelpIn(BaseModel):
    name: Annotated[
        str,
        required_text("Write your name, so your teacher knows who to talk to", 100, "Keep your name under 100 characters"),
    ]
    topic: str
    message: str | None = Field(default=None, max_length=500)

    @field_validator("topic")
    @classmethod
    def _topic(cls, value: str) -> str:
        if value not in HELP_TOPICS:
            raise ValueError("Choose what it is about")
        return value

    @field_validator("message")
    @classmethod
    def _message(cls, value: str | None) -> str | None:
        return (value or "").strip() or None


class FollowUpQuestion(BaseModel):
    id: int
    ask: str
    suggestions: list[str]


class FollowUpOut(BaseModel):
    open: bool
    questions: list[FollowUpQuestion]


class FollowUpAnswerIn(BaseModel):
    id: uuid.UUID
    answers: dict[int, str] = Field(max_length=10)

    @field_validator("answers")
    @classmethod
    def _answers(cls, value: dict[int, str]) -> dict[int, str]:
        written = {key: text.strip() for key, text in value.items() if text.strip()}
        if not written:
            raise ValueError("Write an answer first")
        if any(len(text) > 500 for text in written.values()):
            raise ValueError("Keep each answer under 500 characters")
        return written
