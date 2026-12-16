from app.worker.llm import gemini



def test_gemini_retry_options(monkeypatch):
    captured = {}

    # SDK 클라이언트 대신 넘겨받은 인자를 담아 두는 fake
    def fake_client(**kwargs):
        captured.update(kwargs)

    monkeypatch.setattr(gemini.genai, "Client", fake_client)

    gemini.GeminiClient(api_key="test-key", model="test-model")

    options = captured["http_options"]
    assert options.timeout == 15_000
    assert options.retry_options.attempts == 3
    assert 503 in options.retry_options.http_status_codes