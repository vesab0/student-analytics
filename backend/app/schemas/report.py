from typing import Literal

from pydantic import BaseModel, Field, field_validator

Focus = Literal["skipping", "lateness", "phones"]


class OptionResult(BaseModel):
    label: str
    count: int
    world: float


class QuestionResult(BaseModel):
    code: str
    topic: str
    measure: str
    answered: int
    share: float
    low: float
    high: float
    world: float
    kosovo: float
    previous: float | None
    verdict: Literal["worse", "better", "different", "same"]
    options: list[OptionResult]


class Risk(BaseModel):
    share: float
    drivers: list[str]


class Profile(BaseModel):
    name: str
    text: str
    share: float
    world: float


class Report(BaseModel):
    results: list[QuestionResult]
    risk: Risk | None
    profiles: list[Profile] | None
    previous_title: str | None


class ReportOut(BaseModel):
    received: int
    report: Report | None
    waiting: int
    rejected: list[str]
    consumer_running: bool
    unavailable: str | None = None


class WhatIfIn(BaseModel):
    targets: dict[Focus, float] = Field(default_factory=dict)


class WhatIfOut(BaseModel):
    now: float
    then: float


class FollowUpWording(BaseModel):
    ask: str = Field(max_length=300)
    suggestions: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("ask")
    @classmethod
    def _ask(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Write the question first")
        return value

    @field_validator("suggestions")
    @classmethod
    def _suggestions(cls, value: list[str]) -> list[str]:
        kept = list(dict.fromkeys(s.strip() for s in value if s.strip()))
        if any(len(s) > 100 for s in kept):
            raise ValueError("Keep each suggestion under 100 characters")
        return kept


class FollowUpIn(FollowUpWording):
    focus: Focus | None = None


class FollowUpInfo(BaseModel):
    id: int
    checkin_id: int
    focus: Focus | None
    ask: str
    suggestions: list[str]
    token: str
    status: Literal["open", "closed"]


class FollowUpResult(BaseModel):
    follow_up: FollowUpInfo
    answered: int
    results: list[str] | None
