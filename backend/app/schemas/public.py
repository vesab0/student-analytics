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

# What each follow-up asks. The same wording as the demo.
FOCUS = {
    "skipping": {
        "ask": "Many of us skipped classes lately. What would help you most to come to every class?",
        "options": [
            "Help to catch up, because I’m behind",
            "Lessons that feel more useful or interesting",
            "An easier way to get to school",
            "Fewer problems with other students",
            "Support with something at home",
            "Something else",
            "I don’t skip classes",
        ],
    },
    "lateness": {
        "ask": "Many of us arrived late recently. What would help you most to be on time?",
        "options": [
            "Better transport to school",
            "More time between lessons",
            "Help with my sleep or morning routine",
            "Support with something at home",
            "Something else",
            "I’m not late",
        ],
    },
    "phones": {
        "ask": "Phones interrupt many of our lessons. What would help you most to leave yours alone in class?",
        "options": [
            "One clear rule that everyone follows",
            "A place to put phones during lessons",
            "Lessons with more for us to do",
            "A way for my family to reach me if needed",
            "Something else",
            "My phone doesn’t distract me",
        ],
    },
}


class SurveyQuestion(BaseModel):
    id: int
    topic: str
    text: str
    options: list[OptionOut]
    # Share of PISA students (percent) who chose each option code, if benchmarks are loaded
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


class FollowUpOut(BaseModel):
    open: bool
    ask: str
    options: list[str]


class FollowUpAnswerIn(BaseModel):
    id: uuid.UUID
    option: int = Field(ge=0)
