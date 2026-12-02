"""데모 계정과 가짜 데이터를 처음 상태로 맞춘다.

실행(내 PC, 프로젝트 루트):  python -m scripts.seed_demo
실행(서버, 운영판 compose):   docker compose -f docker-compose.prod.yml run --rm api python -m scripts.seed_demo

여러 번 실행해도 된다. 데모 계정이 없으면 만들고, 있으면 그 계정의 데이터만 지우고 다시 넣는다.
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
            for model in (AiJob, Task, Schedule, Memo):
                session.execute(sa.delete(model).where(model.user_id == user.id))

        session.add_all([
            # 할 일: 오늘 마감, 내일 마감, 지난 마감, 마감 없음, 완료
            Task(user_id=user.id, title="포트폴리오 README 정리", due_date=today, status=TaskStatus.IN_PROGRESS),
            Task(user_id=user.id, title="면접 예상 질문 10개 답변 쓰기", due_date=today + timedelta(days=1)),
            Task(user_id=user.id, title="지난주 회고 작성", due_date=today - timedelta(days=1)),
            Task(user_id=user.id, title="읽을 책 목록 정리"),
            Task(user_id=user.id, title="노트북 백업", due_date=today - timedelta(days=2), status=TaskStatus.DONE),

            # 일정: 앞으로 3개, 지난 것 1개
            Schedule(user_id=user.id, title="팀 회의", start_at=at(1, 10), end_at=at(1, 11)),
            Schedule(user_id=user.id, title="치과 정기 검진", start_at=at(3, 15, 30)),
            Schedule(user_id=user.id, title="스터디 모임", start_at=at(7, 19), end_at=at(7, 21)),
            Schedule(user_id=user.id, title="온라인 세미나", start_at=at(-1, 14), end_at=at(-1, 15)),

            # 메모
            Memo(user_id=user.id, content="회의 결정: 다음 스프린트는 검색 기능부터 시작"),
            Memo(user_id=user.id, content="장보기: 우유, 계란, 사과"),
            Memo(user_id=user.id, content="읽고 싶은 글: 데이터베이스 인덱스 설계 정리"),
        ])

    print(f"데모 계정 준비 완료: {DEMO_EMAIL} / {DEMO_PASSWORD}")
    print("할 일 5개, 일정 4개, 메모 3개")

if __name__ == "__main__":
    seed()