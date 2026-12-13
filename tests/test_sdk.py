from __future__ import annotations

from evalstudio.redaction import redact
from evalstudio.sdk import EvalStudioClient


def test_redaction_is_recursive():
    payload = {
        "authorization": "Bearer abc",
        "nested": {"password": "hunter2", "note": "mail bob@example.com"},
        "items": [{"token": "sk-abcdefghijk12345"}],
        "keep": "visible",
    }
    result = redact(payload)
    assert result["authorization"] == "[REDACTED]"
    assert result["nested"]["password"] == "[REDACTED]"
    assert "bob@example.com" not in result["nested"]["note"]
    assert result["items"][0]["token"] == "[REDACTED]"
    assert result["keep"] == "visible"


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeClient:
    def __init__(self):
        self.sent = []

    def post(self, url, json):
        self.sent.append((url, json))
        return FakeResponse({"id": "t1", "received": json})


def test_sdk_records_nested_spans():
    fake = FakeClient()
    client = EvalStudioClient("http://example.test", http_client=fake)
    with client.trace("run", model="mock", prompt="hello") as recorder:
        with recorder.span("llm.call") as span:
            span["output"] = "hi"
            span["output_tokens"] = 2
            with recorder.span("tool.lookup", kind="tool") as tool:
                tool["error"] = "timeout"
        recorder.completion = "final"

    url, payload = fake.sent[0]
    assert url == "http://example.test/traces"
    assert payload["name"] == "run"
    assert payload["completion"] == "final"
    spans = {s["name"]: s for s in payload["spans"]}
    assert set(spans) == {"llm.call", "tool.lookup"}
    assert spans["tool.lookup"]["parent_span_id"] == spans["llm.call"]["id"]
    assert spans["tool.lookup"]["error"] == "timeout"
    assert payload["output_tokens"] == 0
