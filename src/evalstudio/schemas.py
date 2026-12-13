from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field

CASES: list[dict[str, Any]] = [
    {"input": "What is the capital of France?", "expected": "Paris", "labels": {"category": "qa"}},
    {"input": "What is 17 + 25?", "expected": "42", "labels": {"category": "qa"}},
    {"input": "Who wrote Hamlet?", "expected": "Shakespeare", "labels": {"category": "qa"}},
    {"input": "What is the boiling point of water at sea level?", "expected": "100", "labels": {"category": "qa"}},
    {"input": "What language is used by Django?", "expected": "Python", "labels": {"category": "qa"}},
    {"input": "What does HTTP stand for?", "expected": "Hypertext Transfer Protocol", "labels": {"category": "qa"}},
    {"input": "What is the largest planet?", "expected": "Jupiter", "labels": {"category": "qa"}},
    {"input": "What is the chemical symbol for gold?", "expected": "Au", "labels": {"category": "qa"}},
    {"input": "How many continents are there?", "expected": "7", "labels": {"category": "qa"}},
    {"input": "What year did the first man land on the moon?", "expected": "1969", "labels": {"category": "qa"}},
    {"input": "What is the square root of 144?", "expected": "12", "labels": {"category": "qa"}},
    {"input": "Which database is this project tested against in CI?", "expected": "PostgreSQL", "labels": {"category": "qa"}},
    {"input": "What is the timezone of UTC?", "expected": "UTC", "labels": {"category": "qa"}},
    {"input": "What is the opposite of 'accept'?", "expected": "reject", "labels": {"category": "qa"}},
    {"input": "How many sides does a hexagon have?", "expected": "6", "labels": {"category": "qa"}},
    {"input": "What does CPU stand for?", "expected": "Central Processing Unit", "labels": {"category": "qa"}},
    {"input": "What is the freezing point of water in Celsius?", "expected": "0", "labels": {"category": "qa"}},
    {"input": "Which company created PostgreSQL's predecessor?", "expected": "Berkeley", "labels": {"category": "qa"}},
    {"input": "What is 9 * 9?", "expected": "81", "labels": {"category": "qa"}},
    {"input": "What does 'idempotent' mean in one word?", "expected": "repeatable", "labels": {"category": "edge"}},
    {"input": "Name a statically typed language.", "expected": "Go", "labels": {"category": "edge"}},
    {"input": "What is the plural of 'index'?", "expected": "indices", "labels": {"category": "edge"}},
    {"input": "Return JSON with the answer to 6*7 and a confidence field.", "expected": "42", "labels": {"category": "json"}},
    {"input": "Return JSON with keys answer and confidence for 'capital of Japan'.", "expected": "Tokyo", "labels": {"category": "json"}},
    {"input": "Return JSON with the sum of 3 and 4.", "expected": "7", "labels": {"category": "json"}},
    {"input": "Return JSON describing a healthy status.", "expected": "ok", "labels": {"category": "json"}},
    {"input": "Look up order 123 (inventory tool times out).", "expected": "order 123 is delayed", "labels": {"category": "tool_failure"}},
    {
        "input": "Check shipment 77 (carrier API unavailable).",
        "expected": "shipment 77 is in transit",
        "labels": {"category": "tool_failure"},
    },
    {"input": "Fetch customer 9 (CRM tool fails).", "expected": "customer 9 is active", "labels": {"category": "tool_failure"}},
    {"input": "Quote price for SKU-1 (pricing tool errors).", "expected": "SKU-1 costs 19.99", "labels": {"category": "tool_failure"}},
]

EVALUATORS = [
    {"name": "contains", "kind": "contains", "config": {}},
    {"name": "tool_error", "kind": "tool_error", "config": {}},
    {"name": "judge", "kind": "llm_judge", "config": {"rubric": "Answer is correct, relevant and complete.", "threshold": 0.5}},
]


class SpanIn(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    parent_span_id: str | None = None
    name: str
    kind: str = "llm"
    input: str | None = None
    output: str | None = None
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    error: str | None = None


class TraceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    model: str | None = None
    prompt: str | None = None
    completion: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)
    spans: list[SpanIn] = Field(default_factory=list)


class CaseIn(BaseModel):
    input: str
    expected: str | None = None
    labels: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str | None = None
    cases: list[CaseIn]


class EvaluatorIn(BaseModel):
    name: str
    kind: str
    config: dict[str, Any] = Field(default_factory=dict)


class ExperimentIn(BaseModel):
    name: str
    dataset_id: str
    prompt_name: str = "prompt"
    prompt_version: str = "v1"
    prompt_text: str
    evaluator_names: list[str] = Field(default_factory=list)
    model: str = "mock-model"
