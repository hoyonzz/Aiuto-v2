"""데모 계정과 가짜 데이터를 처음 상태로 맞춘다.

실행(내 PC, 프로젝트 루트):  python -m scripts.seed_demo
실행(서버, 운영판 compose):   docker compose -f docker-compose.prod.yml run --rm api python -m scripts.seed_demo

여러 번 실행해도 된다. 데모 계정이 없으면 만들고, 있으면 그 계정의 데이터만 지우고 다시 넣는다.
최근 24시간의 작업 기록(ai_jobs)은 남긴다. 호출 상한이 이 기록을 세기 때문에, 지우면 상한이 0부터 다시 시작된다.
"""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

import sqlalchemy as sa

from app.core.db import get_sync_db
from app.core.security import hash_password
from app.enums import TaskStatus
from app.models.ai_job import AiJob
from app.models.memo import Memo
from app.models.schedule import Schedule
from app.models.task import Task
from app.models.user import User



DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "aiuto-demo-1234"
KST = ZoneInfo("Asia/Seoul")



def at(
    day_offset: int,
    hour: int,
    minute: int = 0
) -> datetime:
    day = datetime.now(KST).date() + timedelta(days=day_offset)
    return datetime.combine(day, time(hour, minute), tzinfo=KST)

def seed() -> None:
    today = datetime.now(KST).date()

    with get_sync_db() as session:
        user = session.execute(
            sa.select(User).where(User.email == DEMO_EMAIL)
        ).scalar_one_or_none()

        if user is None:
            user = User(email=DEMO_EMAIL, password_hash = hash_password(DEMO_PASSWORD))
            session.add(user)
            session.flush()
        else:
            user.password_hash = hash_password(DEMO_PASSWORD)
            user.is_active = True
            for model in (Task, Schedule, Memo):
                session.execute(sa.delete(model).where(model.user_id == user.id))
            # 상한을 세는 데 쓰는 최근 24시간 기록은 남기고, 지운 글을 가리키던 참조만 비운다
            since = datetime.now(KST) - timedelta(hours=24)
            session.execute(sa.delete(AiJob).where(AiJob.user_id == user.id, AiJob.created_at < since))
            session.execute(sa.update(AiJob).where(AiJob.user_id == user.id).values(result_ref_id=None))

        session.add_all([
            # 할 일: 오늘, 모레, 어제 마감, 마감 없음, 완료
            Task(user_id=user.id, title="세탁소에서 코트 찾기", due_date=today),
            Task(user_id=user.id, title="친구 생일 선물 고르기", due_date=today + timedelta(days=2)),
            Task(user_id=user.id, title="분리수거 내놓기", due_date=today - timedelta(days=1)),
            Task(user_id=user.id, title="읽고 싶던 책 주문하기"),
            Task(user_id=user.id, title="관리비 내기", due_date=today, status=TaskStatus.DONE),

            # 일정: 달력이 비어 보이지 않게 앞뒤 3주에 나눠 둔다
            Schedule(user_id=user.id, title="동네 도서관 강연", start_at=at(-18, 19)),
            Schedule(user_id=user.id, title="가족 저녁", start_at=at(-11, 18, 30)),
            Schedule(user_id=user.id, title="영화 보기", start_at=at(-5, 14)),
            Schedule(user_id=user.id, title="사진 수업", start_at=at(12, 19)),
            Schedule(user_id=user.id, title="친구 집들이", start_at=at(18, 17)),
            Schedule(user_id=user.id, title="팀 회의", start_at=at(1, 10), end_at=at(1, 11)),
            Schedule(user_id=user.id, title="친구들과 저녁", start_at=at(3, 18, 30)),
            Schedule(user_id=user.id, title="치과 정기 검진", start_at=at(7, 15)),
            Schedule(user_id=user.id, title="헬스장 상담", start_at=at(-1, 14)),

            # 메모
            Memo(user_id=user.id, content="장보기: 우유, 계란, 사과", is_pinned=True),
            Memo(user_id=user.id, content="엄마가 좋아하는 꽃은 프리지아"),
            Memo(user_id=user.id, content="다음 여행은 바다가 보이는 숙소로"),
            Memo(user_id=user.id, content="봄에 자전거 타고 양수리까지 가 보기"),
            Memo(user_id=user.id, content="읽고 싶은 책: 가벼운 산문집"),
        ])

    print(f"{datetime.now(KST):%F %T} 데모 데이터 준비 완료: {DEMO_EMAIL}")
    print("할 일 5개, 일정 9개, 메모 5개")

if __name__ == "__main__":
    seed()