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

async def count_recent_jobs(
    session: AsyncSession,
    user_id: uuid.UUID,
    since: datetime,
) -> int:
    stmt = select(func.count()).select_from(AiJob).where(
        AiJob.user_id == user_id,
        AiJob.created_at >= since,
    )
    result = await session.execute(stmt)
    return result.scalar_one()

async def count_all_recent_jobs(
    session: AsyncSession,
    since: datetime,
) -> int:
    # 모든 사용자 합계이기 때문에 user_id 조건을 넣지 않음
    stmt = select(func.count()).select_from(AiJob).where(
        AiJob.created_at >= since,
    )
    result = await session.execute(stmt)
    return result.scalar_one()