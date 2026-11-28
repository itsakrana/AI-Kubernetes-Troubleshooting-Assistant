from fastapi.testclient import TestClient

import k8s_troubleshooter.api.app as api_module
from k8s_troubleshooter.api.app import app


def test_health_endpoint() -> None:
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_dashboard_loads() -> None:
    client = TestClient(app)
    response = client.get("/")
    assert response.status_code == 200


def test_job_diagnosis_redacts_sensitive_values(monkeypatch) -> None:
    class FakeDiagnosis:
        def model_dump(self, mode: str) -> dict[str, str]:
            return {"summary": "token=should-not-leak"}

    monkeypatch.setattr(api_module.engine, "diagnose_job", lambda namespace, name: FakeDiagnosis())
    response = TestClient(app).get("/api/diagnose/job/demo")

    assert response.status_code == 200
    assert "should-not-leak" not in response.text


def test_pod_listing_redacts_sensitive_values(monkeypatch) -> None:
    monkeypatch.setattr(
        api_module.engine,
        "list_pods",
        lambda namespace: [{"name": "demo", "token": "should-not-leak"}],
    )
    response = TestClient(app).get("/api/pods?namespace=default")

    assert response.status_code == 200
    assert "should-not-leak" not in response.text
