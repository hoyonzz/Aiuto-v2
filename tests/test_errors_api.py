from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.main import app
from app.api.v1.endpoints import auth



def auth_header(user_id) -> dict:
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}



def test_401_has_code_and_auth_header(client):
    # 토큰 없이 보호된 API를 부르면 401 + 형식 + 인증 헤더 오는지 테스트
    res = client.get("/api/v1/tasks")
    assert res.status_code == 401
    body = res.json()
    # 표에서 찾은 code
    assert body["code"] == "UNAUTHORIZED"
    assert "message" in body
    # 처리기가 헤더를 버리지 않았는지 테스트
    assert res.headers["www-authenticate"] == "Bearer"

# 404가 정해놓은 형식으로 나오는지 테스트
def test_404_has_code_and_message(client, a_memo):
    res = client.get(
        f"/api/v1/memos/{a_memo['memo']}",
        headers=auth_header(a_memo['b']),
    )
    assert res.status_code == 404
    assert res.json() == {
        "code" : "NOT_FOUND",
        "message": "메모를 찾을 수 없거나 접근 권한이 없습니다.",
    }

# 없는 주소 테스트
def test_unknown_path_404_has_code(client):
    res = client.get("/api/v1/nothing")
    assert res.status_code == 404
    assert res.json()['code'] == "NOT_FOUND"
    assert "detail" not in res.json()

# 중복 가입 오류 테스트
def test_409_has_code_and_message(client, clean_db):
    body = {"email": "dup@test.com", "password": "password123", "password_confirm": "password123"}
    assert client.post("/api/v1/auth/register", json=body).status_code == 201
    res = client.post("api/v1/auth/register", json=body)
    assert res.status_code == 409
    assert res.json() == {'code': "CONFLICT", "message": "이미 등록된 이메일입니다."}

# 422오류 테스트(비밀번호는 전달안하는지 확인)
def test_422_has_details_without_input(client, clean_db):
    body = {"email": "short@test.com", "password": "1234", "password_confirm": "1234"}
    res = client.post("/api/v1/auth/register", json=body)

    assert res.status_code == 422
    data = res.json()
    assert data["code"] == "VALIDATION_ERROR"
    fields = [d["field"] for d in data["details"]]
    assert fields == ["password", "password_confirm"]
    assert "1234" not in res.text

# 예상 못한 예외는 500, 형식 확인, 내부 정보 숨기는지 확인
def test_500_hides_internal_message(monkeypatch):
    async def broken(session, email):
        raise RuntimeError("connection to 172.18.0.3:5432 failed")
    monkeypatch.setattr(auth, "get_user_by_email", broken)

    safe_client = TestClient(app, raise_server_exceptions=False)
    body = {"email" : "boom@test.com", "password": "password123", "password_confirm": "password123"}
    res = safe_client.post("/api/v1/auth/register", json=body)

    assert res.status_code == 500
    assert res.json() == {
        "code" : "INTERNAL_ERROR",
        "message" : "서버 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.",
    }
    assert "172.18.0.3" not in res.text
