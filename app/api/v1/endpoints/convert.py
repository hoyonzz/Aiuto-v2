import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.api.deps import get_current_user, get_db
from app.models.memo import Memo
from app.models.schedule import Schedule
from app.models.task import Task
from app.models.user import User
from app.schemas.convert import ConvertRequest, ConvertResponse
from app.schemas.memo import MemoResponse
from app.schemas.schedule import ScheduleResponse
from app.schemas.task import TaskResponse
from app.services.convert_service import ConvertError, convert_item


router = APIRouter()

# 주소에 적힌 이름 -> (표, 종류 이름)
SOURCES = {
    "tasks": (Task, "task"),
    "schedules": (Schedule, "schedule"),
    "memos": (Memo, "memo"),
}

# 바뀐 종류 -> (응답 모양, 주소에 적을 이름)
TARGETS = {
    "task" : (TaskResponse, "tasks"),
    "schedule": (ScheduleResponse, "schedules"),
    "memo": (MemoResponse, "memos"),
}

@router.post(
    "/{kind}/{item_id}/convert",
    status_code=status.HTTP_201_CREATED,
    response_model=ConvertResponse,
    summary="할 일·일정·메모 종류 바꾸기",
)
async def convert(
    kind: Literal["tasks", "schedules", "memos"],
    item_id: uuid.UUID,
    data: ConvertRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConvertResponse:
    model, old_type = SOURCES[kind]
    try:
        new = await convert_item(db, model, old_type, item_id, current_user.id, data)
    except ConvertError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(e),
        )
    if new is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="찾을 수 없거나 접근 권한이 없습니다.",
        )
    schema, path = TARGETS[data.to]
    response.headers["Location"] = f"/api/v1/{path}/{new.id}"
    return ConvertResponse(type=data.to, item=schema.model_validate(new))