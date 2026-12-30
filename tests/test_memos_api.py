from datetime import datetime

from app.core.security import create_access_token
from app.core.db import get_sync_db
from app.models.memo import Memo


BASE = "/api/v1/memos"


def auth_header(user_id) -> dict:
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}

# A계정
def test_list_shows_my_memo(client, a_memo):
    res = client.get(BASE, headers=auth_header(a_memo["a"]))
    assert res.status_code == 200
    body = res.json()
    assert len(body) == 1
    assert body[0]["id"] == str(a_memo["memo"])
    assert body[0]["content"] == "오늘 회의 결정: 예산 300만"

def test_get_my_memo(client, a_memo):
    res = client.get(f"{BASE}/{a_memo['memo']}", headers=auth_header(a_memo["a"]))
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == str(a_memo["memo"])
    assert body["content"] == "오늘 회의 결정: 예산 300만"
    assert "user_id" not in body

def test_patch_changes_content(client, a_memo):
    url = f"{BASE}/{a_memo['memo']}"
    headers=auth_header(a_memo['a'])
    before = client.get(url, headers=headers).json()

    res = client.patch(url, json={"content": "예산 350만으로 변경"}, headers=headers)

    assert res.status_code == 200
    after = res.json()
    assert after["content"] == "예산 350만으로 변경"
    assert datetime.fromisoformat(after['updated_at']) > datetime.fromisoformat(before["updated_at"])

# 수정 시, 빈값이 들어오는 테스트
def test_patch_empty_body_is_422(client, a_memo):
    res = client.patch(
        f"{BASE}/{a_memo['memo']}",
        json={},
        headers=auth_header(a_memo['a']),
    )
    assert res.status_code == 422

# 수정시 NULL값 보내기
def test_patch_null_content_is_422(client, a_memo):
    res = client.patch(
        f"{BASE}/{a_memo['memo']}",
        json={'content': None},
        headers=auth_header(a_memo['a'])
    )
    assert res.status_code == 422

# 다른 사람의 데이터 접근 테스트(a데이터 조회)
def assert_a_memo_unchanged(client, a_memo):
    res = client.get(f"{BASE}/{a_memo['memo']}", headers=auth_header(a_memo['a']))
    assert res.status_code == 200
    assert res.json()['content'] == "오늘 회의 결정: 예산 300만"

# 다른 사람의 데이터 조회 테스트(B가 A의 데이터 조회)
def test_other_user_cannot_get(client, a_memo):
    res = client.get(
        f"{BASE}/{a_memo['memo']}",
        headers=auth_header(a_memo['b']),
    )
    assert res.status_code == 404
    assert_a_memo_unchanged(client, a_memo)

# 다른 사람의 데이터 수정 테스트
def test_other_user_cannot_patch(client, a_memo):
    res = client.patch(
        f"{BASE}/{a_memo['memo']}",
        json={'content':'남이 바꿈'},
        headers=auth_header(a_memo['b']),
    )
    assert res.status_code == 404
    assert_a_memo_unchanged(client, a_memo)

# 다른 사람의 데이터 삭제 테스트
def test_other_user_cannot_delete(client, a_memo):
    res = client.delete(
        f"{BASE}/{a_memo['memo']}",
        headers=auth_header(a_memo['b']),
    )
    assert res.status_code == 404
    assert_a_memo_unchanged(client, a_memo)

def test_other_user_list_is_empty(client, a_memo):
    res = client.get(BASE, headers=auth_header(a_memo['b']))
    assert res.status_code == 200
    assert res.json() == []

# 메모를 삭제했을 때, 지워지고, result_ref_id가 비워졌는지 확인
def test_delete_my_memo_clears_job_ref(client, a_memo):
    headers = auth_header(a_memo['a'])
    url = f"{BASE}/{a_memo['memo']}"

    assert client.delete(url, headers=headers).status_code == 204
    assert client.get(url, headers=headers).status_code == 404

    job = client.get(f"/api/v1/ai/jobs/{a_memo['job']}", headers=headers).json()
    assert job['result_ref_type'] == "memo"
    assert job['result_ref_id'] is None

def test_patch_only_pin_keeps_content(client, a_memo):
    res = client.patch(
        f"{BASE}/{a_memo['memo']}",
        json={"is_pinned": True},
        headers=auth_header(a_memo['a']),
    )
    assert res.status_code == 200
    body = res.json()
    assert body["is_pinned"] is True
    assert body["content"] == "오늘 회의 결정: 예산 300만"

def test_patch_only_content_keeps_pin(client, a_memo):
    url = f"{BASE}/{a_memo['memo']}"
    headers = auth_header(a_memo["a"])
    client.patch(url, json={"is_pinned": True}, headers=headers)

    res = client.patch(url,
        json={"content": "오늘 회의 결정: 예산 500만"},
        headers=headers)
    
    assert res.status_code == 200
    body = res.json()
    assert body["is_pinned"] is True
    assert body["content"] == "오늘 회의 결정: 예산 500만"

def test_list_shows_pinned_first(client, a_memo):
    headers = auth_header(a_memo["a"])
    with get_sync_db() as session:
        session.add(Memo(user_id=a_memo["a"], content="나중에 쓴 메모"))

    before = client.get(BASE, headers=headers).json()
    assert before[0]["content"] == "나중에 쓴 메모"

    client.patch(f"{BASE}/{a_memo['memo']}", json={"is_pinned": True}, headers=headers)

    after = client.get(BASE, headers=headers).json()
    assert after[0]["content"] == "오늘 회의 결정: 예산 300만"
