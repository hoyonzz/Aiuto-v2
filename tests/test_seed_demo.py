from datetime import datetime, timedelta, timezone

import sqlalchemy as sa

# app
from app.core.db import get_sync_db
from app.models.ai_job import AiJob
from app.models.user import User
from scripts.seed_demo import DEMO_EMAIL, seed


def test_reset_keeps_recent_jobs(clean_db):
    # 초기화해도 최근 24시간 작업 기록은 남아야 호출 상한이 이어진다
    seed()
    now = datetime.now(timezone.utc)
    with get_sync_db() as session:
        user_id = session.scalar(sa.select(User.id).where(User.email == DEMO_EMAIL))
        session.add_all([
            AiJob(user_id=user_id, raw_text="1시간 전", created_at=now - timedelta(hours=1)),
            AiJob(user_id=user_id, raw_text="25시간 전", created_at=now - timedelta(hours=25)),
        ])

    seed()

    with get_sync_db() as session:
        left = session.scalars(sa.select(AiJob.raw_text)).all()
    assert left == ["1시간 전"]
