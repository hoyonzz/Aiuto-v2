import uuid
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field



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

class MemoUpdate(BaseModel):
    content: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="수정할 메모 본문(1~2000자)",
    )