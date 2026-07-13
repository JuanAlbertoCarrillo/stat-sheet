from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import api_client  # noqa: F401 — pytest fixture re-export


def test_health_returns_ok(api_client: TestClient) -> None:
    response = api_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_empty_query_returns_invalid_request(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/query", json={"query": ""})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "invalid_request"
    assert body["error"] == "Query cannot be empty"
    assert body["columns"] == []
    assert body["rows"] == []


def test_whitespace_query_returns_invalid_request(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/query", json={"query": "   "})
    assert response.status_code == 200
    assert response.json()["status"] == "invalid_request"


def test_overlength_query_returns_invalid_request(api_client: TestClient) -> None:
    response = api_client.post("/api/v1/query", json={"query": "x" * 501})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "invalid_request"
    assert "500" in (body["error"] or "")


def test_unknown_entity_without_llm(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/query",
        json={"query": "Average points by Zylon McBasketball in 2024-25"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "unknown_entity"
    assert "Zylon McBasketball" in (body["error"] or "")
    assert body["sql"] is None


def test_unsupported_playoffs_query(api_client: TestClient) -> None:
    response = api_client.post(
        "/api/v1/query",
        json={"query": "Jokic stats in the 2024 playoffs"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "unsupported_query"
    assert body["error"] is not None
