import os
os.environ["POSTGRES_DB"] = "aiuto_test"
os.environ["ALLOW_SIGNUP"] = "true"

import time
import pytest
from alembic.config import Config
from alembic import command
import sqlalchemy as sa

# app
from app.core.db import sync_engine, get_sync_db
from app.models.user import User
from app.models.ai_job import AiJob
from app.enums import AiJobStatus
from app.worker import tasks
from app.worker.llm.base import ClassificationResult, ExtractedData



@pytest.fixture(scope="session")
def migrated_db():
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")

@pytest.fixture
def clean_db(migrated_db):
    assert sync_engine.url.database == "aiuto_test", "테스트 DB가 아니라서 비우지 않고 멈춘다"
    with sync_engine.begin() as conn:
        conn.execute(
            sa.text(
                "TRUNCATE users, ai_jobs, memos, tasks, schedules CASCADE"
            )
        )

@pytest.fixture
def pending_job(clean_db):
    with get_sync_db() as session:
        user = User(email="job@test.com", password_hash="x")
        session.add(user)
        session.flush()
        job = AiJob(user_id=user.id, raw_text="이번주 채용공고 지원 계획 점검", status=AiJobStatus.PENDING)
        session.add(job)
        session.flush()
        job_id = str(job.id)
    return job_id

class FakeLLMClient:
    def __init__(self):
        self.calls = 0
        self.delay = 0

    def classify(self, prompt, now_iso, timezone):
        self.calls += 1
        result = ClassificationResult(intent="memo", confidence=0.9, extracted=ExtractedData(content=prompt), model_used="fake")
        time.sleep(self.delay)
        return result

@pytest.fixture
def fake_llm(monkeypatch):
    fake = FakeLLMClient()
    def give_fake():
        return fake
    monkeypatch.setattr(tasks, "get_llm_client", give_fake)
    return fake

# ---------Task API테스트(11/25)---------
from fastapi.testclient import TestClient

from app.main import app
from app.models.task import Task
from app.enums import Intent

@pytest.fixture(scope="session")
def client(migrated_db):
    with TestClient(app) as c:
        yield c

@pytest.fixture
def a_task(clean_db):
    with get_sync_db() as session:
        user_a = User(email="a@test.com", password_hash="x")
        user_b = User(email="b@test.com", password_hash="x")
        session.add_all([user_a, user_b])
        session.flush()

        task = Task(user_id=user_a.id, title="포트폴리오 정리")
        session.add(task)
        session.flush()

        job = AiJob(
            user_id = user_a.id,
            raw_text = "토요일까지 포트폴리오 정리하기",
            status = AiJobStatus.SUCCESS,
            intent=Intent.TASK,
            result_ref_type="task",
            result_ref_id=task.id,
        )
        session.add(job)
        session.flush()

        ids = {"a":user_a.id, "b":user_b.id, "task":task.id, "job":job.id}

    return ids

from datetime import datetime, timezone, timedelta
from app.models.schedule import Schedule



@pytest.fixture
def a_schedule(clean_db):
    with get_sync_db() as session:
        user_a = User(email="a@test.com", password_hash="x")
        user_b = User(email="b@test.com", password_hash="x")
        session.add_all([user_a, user_b])
        session.flush()

        now = datetime.now(timezone.utc)
        schedule = Schedule(
            user_id = user_a.id,
            title = "치과 예약",
            start_at=now + timedelta(days=1),
        )
        past_schedule = Schedule(
            user_id = user_a.id,
            title = "지난 회의",
            start_at=now - timedelta(days=1),
        )
        session.add_all([schedule, past_schedule])
        session.flush()

        job = AiJob(
            user_id = user_a.id,
            raw_text="내일 오후 3시 치과 예약",
            status=AiJobStatus.SUCCESS,
            intent=Intent.SCHEDULE,
            result_ref_type="schedule",
            result_ref_id=schedule.id,
        )
        session.add(job)
        session.flush()

        ids = {"a": user_a.id, "b": user_b.id, "schedule": schedule.id, "past_schedule": past_schedule.id, "job": job.id}
    return ids

from app.models.memo import Memo

@pytest.fixture
def a_memo(clean_db):
    with get_sync_db() as session:
        user_a = User(email="a@test.com", password_hash="x")
        user_b = User(email="b@test.com", password_hash="x")
        session.add_all([user_a, user_b])
        session.flush()

        memo = Memo(
            user_id = user_a.id,
            content = "오늘 회의 결정: 예산 300만",
        )
        session.add(memo)
        session.flush()

        job = AiJob(
            user_id = user_a.id,
            raw_text="오늘 회의 결정: 예산 300만",
            status=AiJobStatus.SUCCESS,
            intent=Intent.MEMO,
            result_ref_type="memo",
            result_ref_id=memo.id,
        )
        session.add(job)
        session.flush()

        ids = {"a": user_a.id, "b": user_b.id, "memo": memo.id, "job": job.id}
    return ids