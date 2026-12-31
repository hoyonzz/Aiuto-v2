import pytest
import sqlalchemy as sa

# app
from app.core.db import sync_engine
from app.worker import tasks
from app.worker.llm.base import ClassificationResult, ExtractedData



def run_with(job_id, fake_llm, monkeypatch, intent, **extracted):
    # AI가 이런 답을 줬다고 치고 워커를 돌린다
    result = ClassificationResult(
        intent=intent,
        confidence=0.9,
        extracted=ExtractedData(**extracted),
        model_used="fake",
    )
    monkeypatch.setattr(fake_llm, "classify", lambda **kwargs: result)
    tasks.process_ingest_task(job_id)


def fetch_job(conn):
    return conn.execute(sa.text("SELECT status, intent, result_ref_type FROM ai_jobs")).one()

# 시각이 없는 일정은 지금 시각을 지어내지 않고 할 일로 저장한다
def test_schedule_without_time_becomes_task(pending_job, fake_llm, monkeypatch):
    run_with(pending_job, fake_llm, monkeypatch, "schedule", title="정기 회의")

    with sync_engine.connect() as conn:
        job = fetch_job(conn)
        assert (job.status, job.intent, job.result_ref_type) == ("SUCCESS", "TASK", "task")
        assert conn.execute(sa.text("SELECT title, due_date FROM tasks")).one() == ("정기 회의", None)
        assert conn.execute(sa.text("SELECT count(*) FROM schedules")).scalar_one() == 0

# 날짜 형식이 틀리면 PROCESSING에 멈추지 않고 실패로 끝난다
@pytest.mark.parametrize("due_date", ["금요일", "2027-02-30"])
def test_bad_date_marks_failed(pending_job, fake_llm, monkeypatch, due_date):
    run_with(pending_job, fake_llm, monkeypatch, "task", title="보고서", due_date=due_date)

    with sync_engine.connect() as conn:
        assert fetch_job(conn).status == "FAILED"
        assert conn.execute(sa.text("SELECT count(*) FROM tasks")).scalar_one() == 0
