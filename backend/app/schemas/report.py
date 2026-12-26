from typing import Literal

from pydantic import BaseModel, Field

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
    # Accepted answers the consumer has not processed yet
    waiting: int
    # Why the consumer refused answers, oldest first
    rejected: list[str]
    consumer_running: bool
    # Why there is no report although enough students answered
    unavailable: str | None = None


class WhatIfIn(BaseModel):
    targets: dict[Focus, float] = Field(default_factory=dict)


class WhatIfOut(BaseModel):
    now: float
    then: float


class FollowUpIn(BaseModel):
    focus: Focus


class FollowUpInfo(BaseModel):
    id: int
    checkin_id: int
    focus: Focus
    token: str
    status: Literal["open", "closed"]


class FollowUpCount(BaseModel):
    label: str
    count: int


class FollowUpResult(BaseModel):
    follow_up: FollowUpInfo
    answered: int
    # Hidden until enough students have answered
    results: list[FollowUpCount] | None
