from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy as sa

from app.core.config import get_settings
from app.core.db import get_sync_db
from app.core.security import create_access_token
from app.enums import AiJobStatus
from app.main import app
from app.models.ai_job import AiJob
from app.models.user import User
from app.services import ai_job_service
from app.api.v1.endpoints.ai import HOURLY_WINDOW


URL = "/api/v1/ai/ingest"
BODY = {"text": "내일 오전 10시 팀 회의"}



def auth_header(user_id) -> dict:
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}

def count_jobs(user_id) -> int:
    with get_sync_db() as session:
        stmt = sa.select(sa.func.count()).select_from(AiJob).where(AiJob.user_id == user_id)
        return session.execute(stmt).scalar_one()

class FakeTask:
    # Celery 태스트 대신: .delay가 불린 횟수만 기록하고 실제 Redis워커는 쓰지 않음.
    def __init__(self):
        self.calls = []

    def delay(self, job_id):
        self.calls.append(job_id)

@pytest.fixture
def fake_task(monkeypatch):
    fake = FakeTask()
    monkeypatch.setattr(ai_job_service, "process_ingest_task", fake)
    return fake

@pytest.fixture
def limit_2():
    small = get_settings().model_copy(update={"llm_hourly_limit": 2})
    app.dependency_overrides[get_settings] = lambda: small
    yield
    app.dependency_overrides.pop(get_settings, None)

@pytest.fixture
def total_limit_2():
    small = get_settings().model_copy(update={"llm_total_daily_limit": 2})
    app.dependency_overrides[get_settings] = lambda: small
    yield
    app.dependency_overrides.pop(get_settings, None)

@pytest.fixture
def two_users(clean_db):
    with get_sync_db() as session:
        me = User(email="me@test.com", password_hash="x")
        other = User(email="other@test.com", password_hash="x")
        session.add_all([me, other])
        session.flush()
        ids = {"me": me.id, "other": other.id}
    return ids

def add_jobs(user_id, created_at, n):
    with get_sync_db() as session:
        session.add_all([
            AiJob(user_id=user_id, raw_text="이전 입력", status=AiJobStatus.SUCCESS, created_at=created_at)
            for _ in range(n)
        ])

def test_third_ingest_in_hour_is_429(client, two_users, fake_task, limit_2):
    headers = auth_header(two_users["me"])

    assert client.post(URL, json=BODY, headers=headers).status_code == 202
    assert client.post(URL, json=BODY, headers=headers).status_code == 202
    res = client.post(URL, json=BODY, headers=headers)

    assert res.status_code == 429
    assert res.json()["code"] == "TOO_MANY_REQUESTS"
    assert count_jobs(two_users["me"]) == 2
    assert len(fake_task.calls) == 2

def test_jobs_older_than_hour_not_counted(client, two_users, fake_task, limit_2):
    two_hours_ago = datetime.now(timezone.utc) - timedelta(hours=2)
    add_jobs(two_users["me"], two_hours_ago, 2)

    res = client.post(URL, json=BODY, headers=auth_header(two_users["me"]))

    assert res.status_code == 202

def test_other_users_jobs_not_counted(client, two_users, fake_task, limit_2):
    add_jobs(two_users["other"], datetime.now(timezone.utc), 2)

    res = client.post(URL, json=BODY, headers=auth_header(two_users["me"]))

    assert res.status_code == 202

def test_job_just_inside_hour_is_429_with_retry_after(client, two_users, fake_task, limit_2):
    almost_hour_ago = datetime.now(timezone.utc) - (HOURLY_WINDOW -timedelta(seconds=10))
    add_jobs(two_users["me"], almost_hour_ago, 2)
    res = client.post(URL, json=BODY, headers=auth_header(two_users["me"]))

    assert res.status_code == 429
    wait = int(res.headers["Retry-After"])
    assert 10 <= wait <= 11

def test_total_limit_blocks_even_with_own_quota_left(client, two_users, fake_task, total_limit_2):
    # 다른 사용자의 작업 2개(2시간 전) -> 1시간 윈도우 범위 밖, 24시간 윈도우 범위 안 -> 전체 합계로 상한 걸리는것 확인
    two_hours_ago = datetime.now(timezone.utc) - timedelta(hours=2)
    add_jobs(two_users["other"], two_hours_ago, 2)

    res = client.post(URL, json=BODY, headers=auth_header(two_users["me"]))

    assert res.status_code == 429
    wait = int(res.headers["Retry-After"])
    assert 79200 <= wait <= 79201