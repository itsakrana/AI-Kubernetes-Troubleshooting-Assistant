from types import SimpleNamespace

from google import genai

from k8s_troubleshooter.ai.gemini import GeminiAnalyzer


def test_gemini_is_local_only_by_default() -> None:
    analyzer = GeminiAnalyzer(api_key=None, model="gemini-test", enabled=False)
    response, status = analyzer.analyze({"pod": "demo"})
    assert response is None
    assert status == "local-only"


def test_gemini_missing_key_is_safe() -> None:
    analyzer = GeminiAnalyzer(api_key=None, model="gemini-test", enabled=True)
    response, status = analyzer.analyze({"pod": "demo"})
    assert response is None
    assert status == "api-key-not-configured"


def test_gemini_request_has_bounded_timeout(monkeypatch) -> None:
    captured = {}

    class FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace(text='{"summary":"Synthetic diagnosis"}')

    class FakeClient:
        def __init__(self, *, api_key, http_options):
            captured["timeout"] = http_options.timeout
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)
    analyzer = GeminiAnalyzer(
        api_key="unit-test-credential",  # noqa: S105
        model="gemini-test",
        enabled=True,
    )

    response, status = analyzer.analyze({"pod": "demo"})

    assert status == "gemini"
    assert response is not None
    assert response.summary == "Synthetic diagnosis"
    assert captured["timeout"] == 30_000


def test_gemini_timeout_is_reported(monkeypatch) -> None:
    class FakeModels:
        def generate_content(self, **kwargs):
            raise TimeoutError("request timed out")

    class FakeClient:
        def __init__(self, *, api_key, http_options):
            self.models = FakeModels()

    monkeypatch.setattr(genai, "Client", FakeClient)
    analyzer = GeminiAnalyzer(
        api_key="unit-test-credential",  # noqa: S105
        model="gemini-test",
        enabled=True,
    )

    response, status = analyzer.analyze({"pod": "demo"})

    assert response is None
    assert status == "timeout"
