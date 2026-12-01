PREFLIGHT_URL = "/api/v1/tasks"



# 허용된 출처의 사전 요청 200 + 허락 헤더 테스트
def test_preflight_allowed_origin(client):
    res = client.options(
        PREFLIGHT_URL,
        headers = {
            "Origin" : "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == "http://localhost:5173"

# 허용되지 않은 출처의 사전 요청 400, 허락 헤더 없음 테스트
def test_preflight_disallowed_origin(client):
    res = client.options(
        PREFLIGHT_URL,
        headers={
            "Origin": "http://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.status_code == 400
    assert "access-control-allow-origin" not in res.headers