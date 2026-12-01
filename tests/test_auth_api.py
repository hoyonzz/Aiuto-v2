import sqlalchemy as sa

from app.api.v1.endpoints import auth
from app.core.db import get_sync_db
from app.models.user import User



URL = "/api/v1/auth/register"
BODY = {
    "email": "dup@test.com",
    "password": "password123",
    "password_confirm": "password123",
}

def count_users(email:str) -> int:
    # DB에 사용자 몇명인지 카운팅
    with get_sync_db() as session:
        stmt = sa.select(sa.func.count()).select_from(User).where(User.email==email)
        return session.execute(stmt).scalar_one()

def test_register_duplicate_email_is_409(client, clean_db):
    # 첫 가입 성공
    assert client.post(URL, json=BODY).status_code == 201
    # 중복 가입
    res = client.post(URL, json=BODY)
    # 이메일 조회에서 오류
    assert res.status_code == 409
    assert count_users(BODY["email"]) == 1

# 동시가입 테스트(조회를 통과해도 커밋에서 걸리는지 확인)
def test_register_race_returns_409(client, clean_db, monkeypatch):
    assert client.post(URL, json=BODY).status_code ==201

    async def always_none(session, email):
        return None
    monkeypatch.setattr(auth, "get_user_by_email", always_none)

    res = client.post(URL, json=BODY)
    assert res.status_code == 409
    assert count_users(BODY["email"]) == 1