"""Labelled dataset and recorded outputs used by the demo and eval gate."""

from __future__ import annotations

import json

_QA = [
    ("What is the capital of France?", "Paris"),
    ("What is 17 + 25?", "42"),
    ("Who wrote Hamlet?", "Shakespeare"),
    ("What is the boiling point of water at sea level in Celsius?", "100"),
    ("What language is used by Django?", "Python"),
    ("What does HTTP stand for?", "Hypertext Transfer Protocol"),
    ("What is the largest planet?", "Jupiter"),
    ("What is the chemical symbol for gold?", "Au"),
    ("How many continents are there?", "7"),
    ("What year did the first man land on the moon?", "1969"),
    ("What is the square root of 144?", "12"),
    ("Which database is tested in CI by the reference stack?", "PostgreSQL"),
    ("How many sides does a hexagon have?", "6"),
    ("What does CPU stand for?", "Central Processing Unit"),
    ("What is the freezing point of water in Celsius?", "0"),
    ("What is 9 * 9?", "81"),
    ("What is the plural of index?", "indices"),
    ("What is the opposite of accept?", "reject"),
    ("Name a statically typed language.", "Go"),
    ("What does idempotent mean in one word?", "repeatable"),
    ("What is the timezone of UTC?", "UTC"),
    ("What is the capital of Japan?", "Tokyo"),
]

_JSON = [
    ("Return JSON with the answer to 6*7 and a confidence field.", "42"),
    ("Return JSON with keys answer and confidence for the capital of Japan.", "Tokyo"),
    ("Return JSON with the sum of 3 and 4.", "7"),
    ("Return JSON describing a healthy status.", "ok"),
]

_TOOL = [
    ("Look up order 123 (inventory tool times out).", "order 123 is delayed"),
    ("Check shipment 77 (carrier API unavailable).", "shipment 77 is in transit"),
    ("Fetch customer 9 (CRM tool fails).", "customer 9 is active"),
    ("Quote price for SKU-1 (pricing tool errors).", "SKU-1 costs 19.99"),
]

CASES: list[dict] = []
for query, expected in _QA:
    CASES.append({"input": query, "expected": expected, "category": "qa"})
for query, expected in _JSON:
    CASES.append({"input": query, "expected": expected, "category": "json"})
for query, expected in _TOOL:
    CASES.append({"input": query, "expected": expected, "category": "tool_failure"})
for index, case in enumerate(CASES):
    case["id"] = f"case-{index + 1:02d}"

EVALUATORS = [
    {"name": "contains", "kind": "contains", "config": {}},
    {"name": "tool_error", "kind": "tool_error", "config": {}},
    {"name": "rubric", "kind": "rubric", "config": {"threshold": 0.5, "min_words": 1}},
]


def recorded_outputs(regressed: bool = False) -> dict[str, dict]:
    """Recorded outputs for every case. The regressed set simulates a bad prompt."""
    outputs = {}
    for index, case in enumerate(CASES):
        expected = case.get("expected") or ""
        category = case["category"]
        bad = regressed and index % 3 != 0
        if category == "json":
            output = '{"answer": "incomplete"' if bad else json.dumps({"answer": expected, "confidence": 0.9})
        elif category == "tool_failure":
            output = "tool_error: upstream timeout" if bad else f"Handled tool failure gracefully. Final answer: {expected}"
        else:
            output = f"{expected[: max(1, len(expected) // 3)]}… (truncated)" if bad else f"The answer is {expected}."
        outputs[case["id"]] = {
            "output": output,
            "latency_ms": round(40 + (index % 5) * 7 + (25 if bad else 0), 1),
            "input_tokens": 20 + index,
            "output_tokens": len(output.split()),
        }
    return outputs
