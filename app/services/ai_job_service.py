import uuid
from datetime import datetime

# SQLAlchemy
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.models.ai_job import AiJob
from app.enums import AiJobStatus
from app.worker.tasks import process_ingest_task



async def create_and_dispatch(
        session: AsyncSession,
        user_id: uuid.UUID,
        text: str
) -> AiJob:
    job = AiJob(
        user_id=user_id,
        raw_text=text,
        status=AiJobStatus.PENDING
    )
    session.add(job)

    await session.commit()
    await session.refresh(job)

    process_ingest_task.delay(str(job.id))

    return job

async def get_job_status(
    session: AsyncSession,
    job_id: uuid.UUID,
    user_id: uuid.UUID,
) -> AiJob | None:
    stmt = select(AiJob).where(
        AiJob.id == job_id,
        AiJob.user_id == user_id,
    )
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def recent_job_stats(
    session: AsyncSession,
    user_id: uuid.UUID,
    since: datetime
) -> tuple[int, datetime | None]:
    stmt = select(func.count(), func.min(AiJob.created_at)).where(
        AiJob.user_id == user_id,
        AiJob.created_at >= since,
    )
    result = await session.execute(stmt)
    count, oldest = result.one()
    return count, oldest

async def all_recent_job_stats(
    session: AsyncSession,
    since: datetime,
) -> tuple[int, datetime | None]:
    # 모든 사용자 합계이기 때문에 user_id 조건을 넣지 않음
    stmt = select(func.count(), func.min(AiJob.created_at)).select_from(AiJob).where(
        AiJob.created_at >= since,
    )
    result = await session.execute(stmt)
    count, oldest = result.one()
    return count, oldest