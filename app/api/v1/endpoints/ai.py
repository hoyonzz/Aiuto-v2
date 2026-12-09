import uuid
from datetime import datetime, timedelta, timezone

# FastAPI
from fastapi import APIRouter, Depends, status, HTTPException

# SQLAlchemy
from sqlalchemy.ext.asyncio import AsyncSession

# app
from app.api.deps import get_current_user, get_db
from app.core.config import Settings, get_settings

# models
from app.models.user import User

# schemas
from app.schemas.ai_job import IngestResponse, IngestRequest, JobStatusResponse

# services
from app.services.ai_job_service import create_and_dispatch, get_job_status, recent_job_stats, all_recent_job_stats


router = APIRouter()

HOURLY_WINDOW = timedelta(hours=1)
DAILY_WINDOW = timedelta(hours=24)

def retry_after_seconds(oldest: datetime, window: timedelta, now: datetime) -> int:
    # 가장 오래된 작업이 창 밖으로 나가기까지 남은 시간(초)
    # 조건이 경계 순간에 걸리지않도록 1초를 더함
    opens = oldest + window

    left = opens - now

    return int(left.total_seconds()) + 1
    

@router.post(
    "/ingest",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=IngestResponse,
    summary="자연어 입력 비동기 처리 접수"
)
async def ingest_text(
    request: IngestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> IngestResponse:
    now = datetime.now(timezone.utc)
    hourly_since = now - HOURLY_WINDOW
    daily_since = now - DAILY_WINDOW

    recent, my_oldest = await recent_job_stats(db, current_user.id, hourly_since)
    if recent >= settings.llm_hourly_limit:
        wait = retry_after_seconds(my_oldest, HOURLY_WINDOW, now)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="요청이 너무 많습니다. 잠시 후 다시 시도해 주세요.",
            headers={"Retry-After": str(wait)}
        )

    total, all_oldest = await all_recent_job_stats(db, daily_since)
    if total >= settings.llm_total_daily_limit:
        wait = retry_after_seconds(all_oldest, DAILY_WINDOW, now)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="서비스 전체 이용량이 많아 AI 처리를 잠시 멈췄습니다. 나중에 다시 시도해 주세요.",
            headers={"Retry-After": str(wait)}
        )
    
    job = await create_and_dispatch(
        session=db,
        user_id=current_user.id,
        text=request.text
    )
    return IngestResponse(job_id=job.id, status=job.status)

@router.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse,
    summary="AI 비동기 작업 상태 및 결과 단건 조회"
)
async def read_job_status(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobStatusResponse:
    job = await get_job_status(
        session=db,
        job_id=job_id,
        user_id=current_user.id,
    )

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="해당 작업을 찾을 수 없거나 접근 권한이 없습니다.",
        )

    return JobStatusResponse.model_validate(job)