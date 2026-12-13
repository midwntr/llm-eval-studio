"""Deterministic mock model used by the demo and tests. It is not an LLM."""

from __future__ import annotations

import json


class MockModel:
    name = "mock-model"

    def generate(self, prompt_text: str, case: dict) -> dict:
        expected = case.get("expected") or ""
        category = (case.get("labels") or {}).get("category", "qa")
        regressed = "regressed" in prompt_text.lower()

        if category == "json":
            if regressed:
                output = '{"answer": "incomplete"'  # deliberately invalid JSON
            else:
                output = json.dumps({"answer": expected, "confidence": 0.9})
        elif category == "tool_failure":
            if regressed:
                output = "tool_error: upstream timeout while calling inventory"
            else:
                output = f"Handled tool failure gracefully. Final answer: {expected}"
        else:
            if regressed:
                output = f"{expected[: max(1, len(expected) // 3)]}… (truncated)"
            else:
                output = f"The answer is {expected}."

        input_tokens = len(prompt_text.split()) + len(str(case.get("input", "")).split())
        output_tokens = len(output.split())
        latency_ms = round(25 + 0.7 * output_tokens + (120 if category == "tool_failure" else 0), 2)
        return {
            "output": output,
            "latency_ms": latency_ms,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "model": self.name,
        }
