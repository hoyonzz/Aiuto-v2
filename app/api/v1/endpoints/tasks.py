import uuid

from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.task import TaskResponse, TaskUpdate
from app.services.task_service import (get_user_task, list_user_tasks, delete_user_task, complete_user_task, update_user_task)


router = APIRouter()


@router.get("", response_model=list[TaskResponse], summary="내 할 일 목록")
async def list_tasks(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    due_from: date | None = Query(default=None, description="마감일이 이날부터(포함)"),
    due_to: date | None = Query(default=None, description="마감일이 이날까지(포함)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[TaskResponse]:
    tasks = await list_user_tasks(db, current_user.id, limit=limit, offset=offset, due_from=due_from, due_to=due_to)
    result = []
    for t in tasks:
        result.append(TaskResponse.model_validate(t))
    return result 

@router.get("/{task_id}", response_model=TaskResponse, summary="할 일 단건 조회")
async def read_task(
    task_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskResponse:
    task = await get_user_task(db, task_id, current_user.id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="할 일을 찾을 수 없거나 접근 권한이 없습니다.",
        )
    return TaskResponse.model_validate(task)

@router.patch("/{task_id}", response_model=TaskResponse, summary="할 일 수정")
async def update_task(
    task_id: uuid.UUID,
    data: TaskUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskResponse:
    task = await get_user_task(db, task_id, current_user.id)
    if task is None:
        raise HTTPException(
            status_code = status.HTTP_404_NOT_FOUND,
            detail="할 일을 찾을 수 없거나 접근 권한이 없습니다."
        )
    task = await update_user_task(db, task, data)
    return TaskResponse.model_validate(task)

@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT, summary="할 일 삭제")
async def delete_task(
    task_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> None:
    task = await get_user_task(db, task_id, current_user.id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="할 일을 찾을 수 없거나 접근 권한이 없습니다."
        )
    await delete_user_task(db, task)

@router.patch("/{task_id}/complete", response_model=TaskResponse, summary="할 일 완료")
async def complete_task(
    task_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskResponse:
    task = await get_user_task(db, task_id, current_user.id)
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="할 일을 찾을 수 없거나 접근 권한이 없습니다."
        )
    task = await complete_user_task(db, task)
    return TaskResponse.model_validate(task)