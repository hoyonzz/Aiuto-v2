import sqlalchemy as sa

from app.api.v1.endpoints import auth
from app.core.db import get_sync_db
from app.models.user import User

import pytest

from app.core.config import get_settings
from app.main import app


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

# 공개서버 가입 닫혔는지 테스트
@pytest.fixture
def signup_closed():
    closed = get_settings().model_copy(update={"allow_signup": False})
    app.dependency_overrides[get_settings] = lambda: closed
    yield
    app.dependency_overrides.pop(get_settings, None)

def test_register_closed_is_403(client, clean_db, signup_closed):
    res = client.post(URL, json=BODY)

    assert res.status_code == 403
    assert res.json()["code"] == "FORBIDDEN"
    assert count_users(BODY["email"]) == 0

def test_register_closed_hides_existing_email(client, clean_db, signup_closed):
    # 이미 가입된 이메일이어도 409가 아니라 403(이메일 노출 방지)
    with get_sync_db() as session:
        session.add(User(email=BODY["email"], password_hash="x"))

    res = client.post(URL, json=BODY)

    assert res.status_code == 403
    assert count_users(BODY["email"]) == 1
