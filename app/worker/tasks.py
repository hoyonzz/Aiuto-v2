import logging
import uuid

# SQLAlchemy
from sqlalchemy import update

# app
from app.core.db import get_sync_db
from app.enums import AiJobStatus, Intent

# app.models
from app.models.ai_job import AiJob
from app.models.task import Task
from app.models.schedule import Schedule
from app.models.memo import Memo
from app.models.user import User

# app.worker
from app.worker.celery_app import celery_app
from app.worker.llm.factory import get_llm_client
from app.worker.llm.base import ClassificationResult, TransientLLMError, PermanentLLMError

# time관련
from zoneinfo import ZoneInfo
from datetime import datetime, date


logger = logging.getLogger(__name__)

DEFAULT_USER_TIMEZONE = ZoneInfo("Asia/Seoul")

@celery_app.task(name="app.worker.tasks.dummy_task")
def dummy_task(message: str) -> dict:
    logger.info(f"[Celery Worker] 더미 태스크 수신 성공: {message}")
    return {"status": "success", "echo": message}

def mark_failed(job_id: uuid.UUID, reason: str) -> None:
    with get_sync_db() as session:
        job = session.get(AiJob, job_id)
        if job:
            job.status = AiJobStatus.FAILED
            job.error = reason

@celery_app.task(name="app.worker.tasks.process_ingest_task")
def process_ingest_task(job_id: str) -> None:
    try:
        parsed_job_id = uuid.UUID(job_id)
    except ValueError:
        logger.error(f"잘못된 UUID 형식입니다: {job_id}")
        return

    with get_sync_db() as session:
        stmt = (
            update(AiJob)
            .where(AiJob.id == parsed_job_id, AiJob.status == AiJobStatus.PENDING)
            .values(status=AiJobStatus.PROCESSING)
            .returning(AiJob.raw_text)
        )
        row = session.execute(stmt).one_or_none()

        if not row:
            logger.warning(f"[중복 실행 방어] 선점 실패(이미 처리 중이거나 완료됨): {job_id}")
            return

        raw_text = row.raw_text

    now_iso = datetime.now(DEFAULT_USER_TIMEZONE).isoformat()

    try:
        client = get_llm_client()
        result = client.classify(
            prompt=raw_text,
            now_iso=now_iso,
            timezone=str(DEFAULT_USER_TIMEZONE)
        )
    except (TransientLLMError, PermanentLLMError) as e:
        mark_failed(parsed_job_id, str(e))
        logger.error(f"요청사항 AI 분석 실패: {e}")
        return
    except Exception:
        # 예상하지 못한 오류여도 작업을 PROCESSING에 남겨 두지 않는다
        mark_failed(parsed_job_id, "AI 응답을 처리하지 못했습니다")
        logger.exception(f"요청사항 AI 분석 중 예상하지 못한 오류: {job_id}")
        return

    # 저장하다 실패하면 저장한 것은 모두 취소되고, 작업은 실패로 남긴다
    try:
        save_result(parsed_job_id, result)
    except Exception:
        mark_failed(parsed_job_id, "정리한 결과를 저장하지 못했습니다")
        logger.exception(f"결과 저장 실패: {job_id}")


def save_result(job_id: uuid.UUID, result: ClassificationResult) -> None:
    with get_sync_db() as session:
        job = session.get(AiJob, job_id)
        if not job:
            logger.warning(f"작업을 찾을 수 없습니다: {job_id}")
            return

        extracted = result.extracted
        intent = result.intent
        if intent == "schedule" and not extracted.start_at:
            # 시각을 지어내지 않는다. 시각 없는 일정은 할 일로 남긴다
            logger.warning(f"시각이 없는 일정을 할 일로 저장: {job_id}")
            intent = "task"

        created_entity = None
        ref_type = None

        if extracted.title:
            entity_title = extracted.title
        else:
            entity_title = job.raw_text[:30]

        if intent == "task":
            ref_type = "task"

            if extracted.due_date:
                due_date_val = date.fromisoformat(extracted.due_date)
            else:
                due_date_val = None

            created_entity = Task(
                user_id=job.user_id,
                title=entity_title,
                due_date=due_date_val,
            )

        elif intent == "schedule":
            ref_type = "schedule"

            logger.info(f"[LLM 원본 start_at 추출값]: {extracted.start_at}")
            start_at_utc = datetime.fromisoformat(extracted.start_at.replace("Z", "+00:00"))

            created_entity = Schedule(
                user_id=job.user_id,
                title=entity_title,
                start_at=start_at_utc,
            )

        elif intent == "memo":
            ref_type = "memo"

            if extracted.content:
                memo_content = extracted.content
            else:
                memo_content = job.raw_text

            created_entity = Memo(
                user_id=job.user_id,
                content=memo_content
            )

        elif intent == "research":
            ref_type = None
            created_entity = None

        if created_entity is not None:
            session.add(created_entity)
            session.flush()
            ref_id = created_entity.id
        else:
            ref_id = None

        job.status = AiJobStatus.SUCCESS
        job.intent = Intent(intent)
        job.result_ref_type = ref_type
        job.result_ref_id = ref_id

        job.model_used = result.model_used

        logger.info(
            f"[태스크 성공] job_id={job_id}, intent={job.intent}, "
            f"ref_type={job.result_ref_type}, ref_id={job.result_ref_id},"
            f"model_used={job.model_used}"
        )
        