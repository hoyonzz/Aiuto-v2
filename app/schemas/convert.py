# app
from app.schemas.memo import MemoResponse
from app.schemas.schedule import ScheduleResponse
from app.schemas.task import TaskResponse

from datetime import date
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field



class ConvertResponse(BaseModel):
    type: Literal["task", "schedule", "memo"] = Field(
        ...,
        description="바뀐 뒤의 종류"
    )
    item: TaskResponse | ScheduleResponse | MemoResponse = Field(
        ...,
        description="새로 만들어진 것"
    )

class ToSchedule(BaseModel):
    to: Literal["schedule"]
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="비워져 있으면 원래 내용을 옮긴다"
    )
    start_at: AwareDatetime = Field(
        ...,
        description="시작 시각(시간대 포함). 임의로 정하지 않고 반드시 받는다"
    )

class ToMemo(BaseModel):
    to: Literal["memo"]
    content: str | None = Field(
        default=None,
        min_length=1,
        max_length=2000,
        description="비워져 있으면 원래 내용을 옮긴다"
    )

class ToTask(BaseModel):
    to: Literal["task"]
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="비워져 있으면 원래 내용을 옮긴다",
    )
    due_date: date | None = Field(
        default=None,
        description="마감일. 비워져있으면 일정의 날짜를 옮긴다"
    )

ConvertRequest = Annotated[
    ToTask | ToSchedule | ToMemo,
    Field(discriminator="to"),
]