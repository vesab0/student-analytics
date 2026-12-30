import uuid

from pydantic import BaseModel, Field, field_validator

from app.schemas.teacher import OptionOut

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
    name: str = Field(max_length=100)
    topic: str
    message: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Write your name, so your teacher knows who to talk to")
        return value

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
