from datetime import datetime, date

from app.core.db import get_sync_db
from app.models.task import Task
from app.core.security import create_access_token

BASE = "/api/v1/tasks"

def auth_header(user_id) -> dict:
    # swagger의 Authorize 대신 그 사용자의 토큰을 만들어 Authorization헤더로 반환.
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization":f"Bearer {token}"}

def test_list_shows_my_task(client, a_task):
    res = client.get(BASE, headers=auth_header(a_task["a"]))

    assert res.status_code == 200
    assert[t["id"] for t in res.json()] == [str(a_task["task"])]

def test_get_my_task(client, a_task):
    res = client.get(f"{BASE}/{a_task['task']}", headers=auth_header(a_task["a"]))

    assert res.status_code == 200
    assert res.json()["title"] == "포트폴리오 정리"
    assert res.json()["status"] == "TODO"

def test_patch_changes_only_sent_field(client, a_task):
    # 보낸 제목만 바뀌고 나머지는 그대로, updated_at확인
    url = f"{BASE}/{a_task['task']}"
    headers = auth_header(a_task["a"])
    before = client.get(url, headers=headers).json()

    res = client.patch(url, json={"title": "포트폴리오 1차 정리"}, headers=headers)

    assert res.status_code == 200
    after = res.json()
    assert after["title"] == "포트폴리오 1차 정리"
    assert after["due_date"] == before["due_date"]
    assert datetime.fromisoformat(after["updated_at"]) > datetime.fromisoformat(before["updated_at"])

def test_patch_null_title_is_422(client, a_task):
    # 제목을 null로 비우면 422 오류가 뜨는지 검사
    res = client.patch(
        f"{BASE}/{a_task['task']}",
        json={"title":None},
        headers=auth_header(a_task["a"])
    )

    assert res.status_code == 422

def test_complete_sets_done(client, a_task):
    res = client.patch(f"{BASE}/{a_task['task']}/complete", headers=auth_header(a_task["a"]))

    assert res.status_code == 200
    assert res.json()["status"] == "DONE"

def assert_a_task_unchanged(client, a_task):
    # A의 토큰으로 A의 할 일을 다시 조회해서 바뀐게 없는지 확인
    res = client.get(f"{BASE}/{a_task['task']}", headers=auth_header(a_task['a']))
    assert res.status_code == 200
    assert res.json()["title"] == "포트폴리오 정리"
    assert res.json()["status"] == "TODO"

def test_other_user_cannot_get(client, a_task):
    res = client.get(f"{BASE}/{a_task['task']}", headers=auth_header(a_task['b']))
    assert res.status_code == 404
    assert_a_task_unchanged(client, a_task)

def test_other_user_cannot_patch(client, a_task):
    res = client.patch(
        f"{BASE}/{a_task['task']}", json={"title": "남이 바꿈"}, headers=auth_header(a_task["b"]),    
    )
    assert res.status_code == 404
    assert_a_task_unchanged(client, a_task)

def test_other_user_cannot_complete(client, a_task):
    res = client.patch(
        f"{BASE}/{a_task['task']}/complete", headers=auth_header(a_task["b"]) 
    )
    assert res.status_code == 404
    assert_a_task_unchanged(client, a_task)

def test_other_user_cannot_delete(client, a_task):
    res = client.delete(
        f"{BASE}/{a_task['task']}", headers=auth_header(a_task['b'])
    )
    assert res.status_code == 404
    assert_a_task_unchanged(client, a_task)

def test_other_user_list_is_empty(client, a_task):
    res = client.get(BASE, headers=auth_header(a_task['b']))
    assert res.status_code == 200
    assert res.json() == []

def test_delete_my_task_clears_job_ref(client, a_task):
    headers = auth_header(a_task['a'])
    task_url = f"{BASE}/{a_task['task']}"
    
    # 삭제
    res = client.delete(task_url, headers=headers)
    assert res.status_code == 204

    # 삭제 후 다시 조회
    assert client.get(task_url, headers=headers).status_code == 404

    # AI작업 기록은 남고, 할일을 가리키던 칸 확인
    job = client.get(f"/api/v1/ai/jobs/{a_task['job']}", headers=headers).json()
    assert job["result_ref_type"] == "task"
    assert job["result_ref_id"] is None

# 마감일 빠른 순, 마감 없는 할 일은 맨 아래 테스트
def test_list_orders_by_due_date_nulls_last(client, a_task):
    with get_sync_db() as session:
        session.add_all([
            Task(user_id=a_task["a"], title="보고서", due_date=date(2026, 12, 3)),
            Task(user_id=a_task["a"], title="장보기", due_date=date(2026, 12, 1)),
        ])

    res = client.get(BASE, headers=auth_header(a_task["a"]))
    assert res.status_code == 200
    titles = [t["title"] for t in res.json()]
    assert titles == ["장보기", "보고서", "포트폴리오 정리"]

# limit의 경계값 테스트
def test_list_limit_bounds(client, a_task):
    headers = auth_header(a_task["a"])
    assert client.get(BASE, params={'limit': 100}, headers=headers).status_code==200

    for bad in (101, 0):
        res = client.get(BASE, params={'limit': bad}, headers=headers)
        assert res.status_code == 422
        assert res.json()["details"][0]["field"] == "limit"

# offset 경계값 테스트(음수)
def test_list_negative_offset_is_422(client, a_task):
    res = client.get(BASE, params={"offset": -1}, headers=auth_header(a_task["a"]))
    assert res.status_code == 422
    assert res.json()["details"][0]["field"] == "offset"