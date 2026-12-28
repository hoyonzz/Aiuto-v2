import threading
from datetime import datetime, timezone

# app
from app.core.db import get_sync_db
from app.core.security import create_access_token
from app.models.ai_job import AiJob
from app.models.schedule import Schedule


START_AT = "2026-12-30T15:00:00+09:00"


def auth_header(user_id) -> dict:
    token = create_access_token({"sub":str(user_id)})
    return {"Authorization": f"Bearer {token}"}

def convert_url(a_task) -> str:
    return f"/api/v1/tasks/{a_task['task']}/convert"

def assert_task_still_there(client, a_task):
    # 실패한 요청 뒤에 A의 할 일이 그대로 있는지 확인
    res = client.get(f"/api/v1/tasks/{a_task['task']}", headers=auth_header(a_task["a"]))
    assert res.status_code == 200

# 1. 할 일 -> 일정: 일정이 생기고, 할 인은 삭제되고, 작업 기록이 새 일정을 가르키는지 테스트
def test_task_to_schedule(client, a_task):
    headers = auth_header(a_task["a"])

    res = client.post(convert_url(a_task), json={"to": "schedule", "start_at": START_AT}, headers=headers)

    assert res.status_code == 201
    assert res.json()["type"] == "schedule"
    new_id = res.json()["item"]["id"]
    assert client.get(f"/api/v1/schedules/{new_id}", headers=headers).status_code == 200
    assert client.get(f"/api/v1/tasks/{a_task['task']}", headers=headers).status_code == 404

    with get_sync_db() as session:
        job = session.get(AiJob, a_task["job"])
        assert job.result_ref_type == "schedule"
        assert str(job.result_ref_id) == new_id
        assert job.intent.value == 'task'

# 2. 시각 없이 일정을 바꾸면 422, 할 일은 그대로인지 테스트
def test_schedule_without_start_at_is_422(client, a_task):
    res = client.post(convert_url(a_task), json={"to": "schedule"}, headers=auth_header(a_task['a']))
    assert res.status_code == 422
    assert_task_still_there(client, a_task)

# 3. 다른 사용자가 바꾸려 하면 404, 할 일은 그대로인지 테스트
def test_other_user_change_404(client, a_task):
    res = client.post(convert_url(a_task), json={"to": "memo"}, headers=auth_header(a_task['b']))
    assert res.status_code == 404
    assert_task_still_there(client, a_task)

# 4. 같은 종류로 바꾸면 422, 할 일은 그대로인지 테스트
def test_same_type_change_422(client, a_task):
    res = client.post(convert_url(a_task), json={"to": "task"}, headers=auth_header(a_task['a']))
    assert res.status_code == 422
    assert_task_still_there(client, a_task)

# 5. 동시에 두 번 눌러도 메모는 하나만 생기는지 테스트
def test_convert_twice_at_once(client, a_task):
    headers = auth_header(a_task["a"])
    codes = []
    barrier = threading.Barrier(2, timeout=5)

    def press():
        barrier.wait()
        res = client.post(convert_url(a_task), json={"to":"memo"}, headers=headers)
        codes.append(res.status_code)

    threads = [threading.Thread(target=press) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(codes) == [201, 404]
    assert len(client.get("/api/v1/memos", headers=headers).json()) == 1

# 6. 한국 시간 12/30 0시 30분은 UTC로 12/29다. 마감일은 한국 날짜인지 테스트
def test_schedule_to_task_uses_korean_date(client, a_schedule):
    with get_sync_db() as session:
        schedule = session.get(Schedule, a_schedule["schedule"])
        schedule.start_at = datetime(2026, 12, 29, 15, 30, tzinfo=timezone.utc)

    res = client.post(
        f"/api/v1/schedules/{a_schedule['schedule']}/convert",
        json={"to": "task"},
        headers=auth_header(a_schedule["a"]),
    )

    assert res.status_code == 201
    assert res.json()["item"]["due_date"] == "2026-12-30"
