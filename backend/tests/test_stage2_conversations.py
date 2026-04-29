from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def test_create_and_list_conversations(stage1_test_env) -> None:
    client = TestClient(create_app())

    kb_response = client.post(
        "/api/knowledge-bases",
        json={"name": "kb_stage2", "description": "stage2 integration"},
    )
    assert kb_response.status_code == 201
    kb_id = kb_response.json()["data"]["id"]

    create_response = client.post(
        "/api/conversations",
        json={"knowledge_base_id": kb_id},
    )
    assert create_response.status_code == 201
    create_payload = create_response.json()
    assert create_payload["code"] == 0
    assert create_payload["data"]["scope"]["knowledge_base_id"] == kb_id

    list_response = client.get("/api/conversations")
    assert list_response.status_code == 200
    list_payload = list_response.json()
    assert list_payload["code"] == 0
    assert len(list_payload["data"]) == 1
    assert list_payload["data"][0]["scope"]["knowledge_base_id"] == kb_id


def test_create_conversation_rejects_unknown_knowledge_base(stage1_test_env) -> None:
    client = TestClient(create_app())

    create_response = client.post(
        "/api/conversations",
        json={"knowledge_base_id": "00000000-0000-0000-0000-000000000001"},
    )
    assert create_response.status_code == 404
