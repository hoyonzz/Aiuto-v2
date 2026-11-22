import uuid
from datetime import datetime, date
from pydantic import BaseModel, ConfigDict, Field, model_validator

# app
from app.enums import TaskStatus



class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID = Field(
        ...,
        description="할 일 고유 식별자(UUID)"
    )
    title: str = Field(
        ...,
        max_length=255,
        description="할 일 제목"
    )
    due_date: date | None = Field(
        default=None,
        description="마감일(없으면 null)"
    )
    status: TaskStatus = Field(
        description="할 일 상태(TODO, IN_PROGRESS, DONE)",
    )
    created_at: datetime = Field(
        ...,
        description="할 일이 만들어진 시각(UTC)",
    )
    updated_at: datetime = Field(
        ...,
        description="할 일이 마지막으로 수정된 시각(UTC)",
    )

class TaskUpdate(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=255,
        description="수정할 제목"
    )
    due_date: date | None = Field(
        default=None,
        description="수정할 마감일, null이면 마감일 삭제"
    )
    status: TaskStatus | None = Field(
        default=None,
        description="수정할 작업상태(TODO, IN_PROGRESS, DONE)"
    )
    @model_validator(mode="after")
    def reject_null_for_required(self) -> "TaskUpdate":
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("제목은 비울 수 없습니다.")
        elif "status" in self.model_fields_set and self.status is None:
            raise ValueError("상태는 비울 수 없습니다.")
        return self