import uuid
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field

Id = Annotated[int, Field(ge=1, le=2**31 - 1)]
Code = Annotated[int, Field(ge=0, le=32767)]


class AnswerMessage(BaseModel):
    submission_id: uuid.UUID
    checkin_id: Id
    source: Literal["live", "replay", "sample"]
    received_at: AwareDatetime
    answers: dict[Id, Code] = Field(min_length=1, max_length=12)
