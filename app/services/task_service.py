import uuid
from datetime import date

# SQLAlchemy
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.models.task import Task
from app.schemas.task import TaskUpdate
from app.models.ai_job import AiJob
from app.enums import TaskStatus



async def get_user_task(
    session: AsyncSession,
    task_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Task | None:
    stmt = select(Task).where(
        Task.id == task_id,
        Task.user_id == user_id,
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def list_user_tasks(
    session: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
    due_from: date | None = None,
    due_to: date | None = None,
) -> list[Task]:
    stmt = select(Task).where(
        Task.user_id == user_id,
    )
    if due_from is not None:
        stmt = stmt.where(Task.due_date >= due_from)
    if due_to is not None:
        stmt = stmt.where(Task.due_date <= due_to)
    stmt = stmt.order_by(Task.due_date.asc().nulls_last(), Task.created_at.desc(), Task.id).limit(limit).offset(offset)
    result = await session.execute(stmt)
    return list(result.scalars().all())
    
async def update_user_task(
    session: AsyncSession,
    task: Task,
    data: TaskUpdate,
) -> Task:
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(task, field, value)
    await session.commit()
    await session.refresh(task)
    return task

async def delete_user_task(
    session: AsyncSession,
    task: Task,
) -> None:
    stmt = update(AiJob).where(
        AiJob.user_id == task.user_id,
        AiJob.result_ref_type == "task",
        AiJob.result_ref_id == task.id,
    ).values(result_ref_id=None)
    await session.execute(stmt)
    await session.delete(task)
    await session.commit()

async def complete_user_task(
    session: AsyncSession,
    task: Task,
) -> Task:
    task.status = TaskStatus.DONE
    await session.commit()
    await session.refresh(task)
    return task