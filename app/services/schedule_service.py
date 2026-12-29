import uuid
from datetime import datetime, timezone

# SQLAlchemy
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.models.schedule import Schedule
from app.schemas.schedule import ScheduleUpdate
from app.models.ai_job import AiJob



# 찾기
async def get_user_schedule(
    session: AsyncSession,
    schedule_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Schedule | None:
    stmt = select(Schedule).where(
        Schedule.id == schedule_id,
        Schedule.user_id == user_id,
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

# 목록
async def list_user_schedules(
    session: AsyncSession,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
    past: bool,
    start_from: datetime | None = None,
    start_to: datetime | None = None,
) -> list[Schedule]:
    now = datetime.now(timezone.utc)
    stmt = select(Schedule).where(
        Schedule.user_id == user_id
    )
    if start_from is not None or start_to is not None:
    # 기간을 주면 past는 보지 않음
        if start_from is not None:
            stmt = stmt.where(Schedule.start_at >= start_from)
        if start_to is not None:
            stmt = stmt.where(Schedule.start_at < start_to)
        stmt = stmt.order_by(Schedule.start_at.asc(), Schedule.id)
    elif not past: # 지금 기준으로 오름차순
        stmt = stmt.where(Schedule.start_at >= now).order_by(Schedule.start_at.asc(), Schedule.id)
    else:
        stmt = stmt.where(Schedule.start_at < now).order_by(Schedule.start_at.desc(), Schedule.id)
    stmt = stmt.limit(limit).offset(offset)
    
    result = await session.execute(stmt)
    return list(result.scalars().all())

# 수정    
async def update_user_schedule(
    session: AsyncSession,
    schedule: Schedule,
    data: ScheduleUpdate,
) -> Schedule:
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(schedule, field, value)
    await session.commit()
    await session.refresh(schedule)
    return schedule

# 삭제
async def delete_user_schedule(
    session: AsyncSession,
    schedule: Schedule,
) -> None:
    stmt = update(AiJob).where(
        AiJob.user_id == schedule.user_id,
        AiJob.result_ref_type == "schedule",
        AiJob.result_ref_id == schedule.id,
    ).values(result_ref_id=None)
    await session.execute(stmt)
    await session.delete(schedule)
    await session.commit()