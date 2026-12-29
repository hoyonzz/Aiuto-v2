from datetime import datetime, timedelta, timezone

from app.core.db import get_sync_db
from app.models.schedule import Schedule
from app.core.security import create_access_token


BASE = "/api/v1/schedules"



def auth_header(user_id) -> dict:
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}

# A계정
def test_list_shows_my_schedule(client, a_schedule):
    res = client.get(BASE, headers=auth_header(a_schedule["a"]))
    assert res.status_code == 200
    body = res.json()
    assert len(body) == 1
    assert body[0]["id"] == str(a_schedule["schedule"])

def test_get_my_schedule(client, a_schedule):
    res = client.get(f"{BASE}/{a_schedule['schedule']}", headers=auth_header(a_schedule["a"]))
    assert res.status_code == 200
    assert res.json()["title"] == "치과 예약"
    assert res.json()["end_at"] is None

def test_patch_start_at_with_timezone_returns_utc(client, a_schedule):
    # 한국 시각 9시로 보내면, 같은 순간이 UTC로 돌아오는지 확인
    res = client.patch(
        f"{BASE}/{a_schedule['schedule']}",
        json={"start_at": "2026-11-28T15:00:00+09:00"},
        headers=auth_header(a_schedule['a'])
    )
    assert res.status_code == 200
    parsed = datetime.fromisoformat(res.json()["start_at"])
    assert parsed == datetime(2026, 11, 28, 6, 0, tzinfo=timezone.utc)
    assert parsed.utcoffset() == timedelta(0)

def test_patch_naive_start_at_is_422(client, a_schedule):
    # 시간대가 없는 시각이 잘 막히는지
    res = client.patch(
        f"{BASE}/{a_schedule['schedule']}",
        json={"start_at": "2026-11-28T15:00:00"},
        headers=auth_header(a_schedule["a"]),
    )
    assert res.status_code == 422

# B계정으로 A계정 일정 조회
def assert_a_schedule_unchanged(client, a_schedule):
    res = client.get(f"{BASE}/{a_schedule['schedule']}", headers=auth_header(a_schedule['a']))
    assert res.status_code == 200
    assert res.json()["title"] == "치과 예약"

def test_other_user_cannot_get(client, a_schedule):
    res = client.get(f"{BASE}/{a_schedule['schedule']}", headers=auth_header(a_schedule['b']))
    assert res.status_code == 404
    assert_a_schedule_unchanged(client, a_schedule)

def test_other_user_cannot_patch(client, a_schedule):
    res = client.patch(
        f"{BASE}/{a_schedule['schedule']}",
        json={"title": "남이 바꿈"},
        headers=auth_header(a_schedule['b'])
    )
    assert res.status_code == 404
    assert_a_schedule_unchanged(client, a_schedule)

def test_other_user_cannot_delete(client, a_schedule):
    res = client.delete(f"{BASE}/{a_schedule['schedule']}", headers=auth_header(a_schedule['b']))
    assert res.status_code == 404
    assert_a_schedule_unchanged(client, a_schedule)

def test_other_user_list_is_empty(client, a_schedule):
    res = client.get(BASE, headers=auth_header(a_schedule['b']))
    assert res.status_code == 200
    assert res.json() == []

# 삭제
def test_delete_my_schedule_clears_job_ref(client, a_schedule):
    headers = auth_header(a_schedule['a'])
    url = f"{BASE}/{a_schedule['schedule']}"

    assert client.delete(url, headers=headers).status_code == 204
    assert client.get(url, headers=headers).status_code == 404

    job = client.get(f"/api/v1/ai/jobs/{a_schedule['job']}", headers=headers).json()
    assert job["result_ref_type"] == "schedule"
    assert job["result_ref_id"] is None

    # past옵션 테스트
def test_list_past_shows_only_past(client, a_schedule):
    res = client.get(
        BASE,
        params={"past": "true"},
        headers=auth_header(a_schedule["a"]),
    )
    assert res.status_code == 200
    body = res.json()
    assert len(body) == 1
    assert body[0]["id"] == str(a_schedule["past_schedule"])

# 일정 날짜순 테스트
def test_list_upcoming_ordered_by_start_at(client, a_schedule):
    now = datetime.now(timezone.utc)
    with get_sync_db() as session:
        session.add_all([
            Schedule(user_id=a_schedule["a"], title="여행", start_at=now + timedelta(days=3)),
            Schedule(user_id=a_schedule["a"], title="면접", start_at=now + timedelta(days=2)),
        ])
    res = client.get(BASE, headers=auth_header(a_schedule["a"]))
    assert res.status_code == 200
    titles = [s["title"] for s in res.json()]
    assert titles == ["치과 예약", "면접", "여행"]

# 기간 조회: 시작 시각은 포함하고 끝 시각은 포함하지 않는다.
def test_list_range_includes_start_excludes_end(client, a_schedule):
    kst = timezone(timedelta(hours=9))
    with get_sync_db() as session:
        session.add_all([
            Schedule(user_id=a_schedule["a"], title="월요일 0시", start_at=datetime(2026, 11, 2, 0, 0, tzinfo=kst)),
            Schedule(user_id=a_schedule["a"], title="일요일 밤", start_at=datetime(2026, 11, 8, 23, 59, tzinfo=kst)),
            Schedule(user_id=a_schedule["a"], title="다음 주 월요일 0시", start_at=datetime(2026, 11, 9, 0, 0, tzinfo=kst)),
        ])
    res = client.get(
        BASE,
        params={"start_from": "2026-11-02T00:00:00+09:00", "start_to": "2026-11-09T00:00:00+09:00"},
        headers=auth_header(a_schedule["a"]),
    )
    assert res.status_code == 200
    assert [s["title"] for s in res.json()] == ["월요일 0시", "일요일 밤"]