import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator



class MemoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID = Field(
        ...,
        description="메모 고유 식별자(UUID)"
    )
    content: str = Field(
        ...,
        description="메모 본문",
    )
    created_at: datetime = Field(
        ...,
        description="메모가 만들어진 시각(UTC)",
    )
    updated_at: datetime = Field(
        ...,
        description="메모가 마지막으로 수정된 시각(UTC)",
    )
    is_pinned: bool = Field(
        ...,
        description="고정 여부(true면 고정, false면 해제),"
    )

class MemoUpdate(BaseModel):
    content: str | None = Field(
        default=None,
        min_length=1,
        max_length=2000,
        description="수정할 메모 본문(1~2000자)",
    )
    is_pinned: bool | None = Field(
        default=None,
        description="고정 여부(true면 고정, false면 해제)",
    )
    @model_validator(mode="after")
    def reject_null_for_required(self) -> "MemoUpdate":
        if "content" in self.model_fields_set and self.content is None:
            raise ValueError("메모 내용을 비울 수 없습니다.")
        if "is_pinned" in self.model_fields_set and self.is_pinned is None:
            raise ValueError("고정 여부는 비울 수 없습니다.")
        if not self.model_fields_set:
            raise ValueError("바꿀 값이 존재하지 않습니다.")
        return self