from fastapi.testclient import TestClient

from app.main import create_app


def test_health_endpoint_returns_backend_status() -> None:
    client = TestClient(create_app())

    response = client.get("/health")

    assert response.status_code == 200

    payload = response.json()
    assert payload["service"] == "RagQA Backend"
    assert payload["status"] in {"ok", "degraded"}
    assert payload["checks"]["ai_config"]["file_exists"] is True
    assert "connected" in payload["checks"]["database"]
    assert "connected" in payload["checks"]["redis"]
