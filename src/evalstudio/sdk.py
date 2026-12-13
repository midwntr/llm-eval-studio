"""Python SDK for recording traces, spans and nested tool calls."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import httpx


class Recorder:
    def __init__(self, name: str, model: str | None, prompt: str | None):
        self.name = name
        self.model = model
        self.prompt = prompt
        self.completion: str | None = None
        self.input_tokens = 0
        self.output_tokens = 0
        self.spans: list[dict[str, Any]] = []
        self.metadata: dict[str, Any] = {}
        self._stack: list[dict[str, Any]] = []

    @contextmanager
    def span(self, name: str, kind: str = "llm") -> Iterator[dict[str, Any]]:
        span: dict[str, Any] = {
            "id": uuid.uuid4().hex,
            "name": name,
            "kind": kind,
            "input": None,
            "output": None,
            "input_tokens": 0,
            "output_tokens": 0,
            "error": None,
            "parent_span_id": self._stack[-1]["id"] if self._stack else None,
        }
        started = time.perf_counter()
        self._stack.append(span)
        try:
            yield span
        finally:
            self._stack.pop()
            span["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)
            self.spans.append(span)

    def payload(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "model": self.model,
            "prompt": self.prompt,
            "completion": self.completion,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "latency_ms": round(sum(s.get("latency_ms", 0) for s in self.spans), 2),
            "metadata": self.metadata,
            "spans": self.spans,
        }


class EvalStudioClient:
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        timeout: float = 10.0,
        http_client: httpx.Client | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self._client = http_client or httpx.Client(timeout=timeout)

    def _send(self, path: str, payload: dict) -> dict:
        response = self._client.post(f"{self.base_url}{path}", json=payload)
        response.raise_for_status()
        return response.json()

    def record_trace(self, payload: dict) -> dict:
        return self._send("/traces", payload)

    @contextmanager
    def trace(
        self, name: str, model: str | None = None, prompt: str | None = None
    ) -> Iterator[Recorder]:
        recorder = Recorder(name, model, prompt)
        yield recorder
        self.record_trace(recorder.payload())
