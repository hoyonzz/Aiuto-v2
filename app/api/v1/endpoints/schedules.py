import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import AwareDatetime

# app
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.schedule import ScheduleResponse, ScheduleUpdate
from app.services.schedule_service import (get_user_schedule, list_user_schedules, update_user_schedule, delete_user_schedule)


router = APIRouter()


@router.get("", response_model=list[ScheduleResponse], summary="내 일정 목록")
async def list_schedules(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    past: bool = Query(default=False, description="False(기본)면 앞으로의 일정, True이면 지난 일정"),
    start_from: AwareDatetime | None = Query(default=None, description="이 시각부터(포함). 기간을 주면 past는 보지 않는다"),
    start_to: AwareDatetime | None = Query(default=None, description="이 시각 전까지(포함하지 않음)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ScheduleResponse]:
    schedules = await list_user_schedules(db, current_user.id, limit=limit, offset=offset, past=past, start_from=start_from, start_to=start_to)
    result = []
    for s in schedules:
        result.append(ScheduleResponse.model_validate(s))
    return result 

@router.get("/{schedule_id}", response_model=ScheduleResponse, summary="일정 단건 조회")
async def read_schedule(
    schedule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ScheduleResponse:
    schedule = await get_user_schedule(db, schedule_id, current_user.id)
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="일정을 찾을 수 없거나 접근 권한이 없습니다.",
        )
    return ScheduleResponse.model_validate(schedule)

@router.patch("/{schedule_id}", response_model=ScheduleResponse, summary="일정 수정")
async def update_schedule(
    schedule_id: uuid.UUID,
    data: ScheduleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ScheduleResponse:
    schedule = await get_user_schedule(db, schedule_id, current_user.id)
    if schedule is None:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND,
            detail="일정을 찾을 수 없거나 접근 권한이 없습니다."
        )
    schedule = await update_user_schedule(db, schedule, data)
    return ScheduleResponse.model_validate(schedule)

@router.delete("/{schedule_id}", status_code=status.HTTP_204_NO_CONTENT, summary="일정 삭제")
async def delete_schedule(
    schedule_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> None:
    schedule = await get_user_schedule(db, schedule_id, current_user.id)
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="일정을 찾을 수 없거나 접근 권한이 없습니다."
        )
    await delete_user_schedule(db, schedule)