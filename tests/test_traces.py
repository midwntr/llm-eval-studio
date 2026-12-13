from __future__ import annotations


def test_trace_ingestion_redacts_secrets_and_stores_spans(client):
    response = client.post(
        "/traces",
        json={
            "name": "checkout",
            "model": "mock-model",
            "prompt": "email alice@example.com with Authorization: Bearer abcdefghijkl",
            "completion": "done",
            "metadata": {"api_key": "sk-supersecret123456", "user": "bob"},
            "spans": [
                {
                    "name": "llm.call",
                    "kind": "llm",
                    "input": "token ghp_abcdefghijk12345",
                    "latency_ms": 12.5,
                    "output_tokens": 3,
                }
            ],
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert "alice@example.com" not in body["prompt"]
    assert "Bearer [REDACTED]" in body["prompt"]
    assert body["metadata"]["api_key"] == "[REDACTED]"
    assert body["metadata"]["user"] == "bob"
    assert "ghp_" not in body["spans"][0]["input"]
    assert body["spans"][0]["latency_ms"] == 12.5

    traces = client.get("/traces").json()
    assert len(traces) == 1


def test_invalid_trace_rejected(client):
    assert client.post("/traces", json={"model": "x"}).status_code == 422
