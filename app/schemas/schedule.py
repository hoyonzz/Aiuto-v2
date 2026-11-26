import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator, AwareDatetime



class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID = Field(
        ...,
        description="일정 고유 식별자(UUID)"
    )
    title: str = Field(
        ...,
        max_length=255,
        description="일정 제목"
    )
    start_at: datetime = Field(
        ...,
        description="일정 시작 시각(UTC)"
    )
    end_at: datetime | None = Field(
        default=None,
        description="일정 종료 시각(UTC), 없으면 null"
    )
    created_at: datetime = Field(
        ...,
        description="일정이 만들어진 시각(UTC)",
    )
    updated_at: datetime = Field(
        ...,
        description="일정이 마지막으로 수정된 시각(UTC)",
    )

class ScheduleUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="수정할 제목"
    )
    start_at: AwareDatetime | None = Field(
        default=None,
        description="수정할 시작 시각(시간대 포함, 예: 2026-11-28T15:00:00+09:00)"
    )
    @model_validator(mode="after")
    def reject_null_for_required(self) -> "ScheduleUpdate":
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("제목은 비울 수 없습니다.")
        elif "start_at" in self.model_fields_set and self.start_at is None:
            raise ValueError("시작 시간은 비울 수 없습니다.")
        return self