"""Deterministic evaluators plus a clearly-labelled mock LLM judge."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class Evaluation:
    name: str
    passed: bool
    score: float
    reason: str
    judge: dict | None = None

    def as_dict(self) -> dict:
        return asdict(self)


def _text(output: str | None) -> str:
    return (output or "").strip()


def exact_match(config: dict, case: dict, output: str) -> Evaluation:
    expected = _text(case.get("expected")).lower()
    got = _text(output).lower()
    passed = bool(expected) and got == expected
    return Evaluation("exact_match", passed, 1.0 if passed else 0.0, f"expected={expected!r} got={got!r}")


def contains(config: dict, case: dict, output: str) -> Evaluation:
    needles = config.get("values") or ([case["expected"]] if case.get("expected") else [])
    text = _text(output).lower()
    missing = [n for n in needles if str(n).lower() not in text]
    passed = not missing
    return Evaluation("contains", passed, 1.0 if passed else 0.0, f"missing={missing}")


def regex(config: dict, case: dict, output: str) -> Evaluation:
    pattern = config.get("pattern", "")
    passed = bool(pattern) and re.search(pattern, _text(output)) is not None
    return Evaluation("regex", passed, 1.0 if passed else 0.0, f"pattern={pattern!r} matched={passed}")


def json_valid(config: dict, case: dict, output: str) -> Evaluation:
    required = config.get("required_keys", [])
    try:
        parsed = json.loads(_text(output))
    except json.JSONDecodeError as exc:
        return Evaluation("json_valid", False, 0.0, f"invalid JSON: {exc}")
    missing = [key for key in required if key not in parsed]
    passed = not missing
    return Evaluation("json_valid", passed, 1.0 if passed else 0.0, f"missing_keys={missing}")


def tool_error(config: dict, case: dict, output: str) -> Evaluation:
    text = _text(output).lower()
    markers = config.get("markers", ["tool_error", "tool failed", "error:"])
    failed = any(marker in text for marker in markers)
    return Evaluation("tool_error", not failed, 0.0 if failed else 1.0, f"tool_failure={failed}")


def mock_judge(config: dict, case: dict, output: str) -> Evaluation:
    """Deterministic rubric judge. Labelled mock: no model is called."""
    rubric = config.get("rubric", "Answer must be correct and complete.")
    keywords = [w.lower() for w in re.findall(r"[A-Za-z]{4,}", rubric)]
    expected = _text(case.get("expected")).lower()
    text = _text(output).lower()
    hits = sum(1 for word in set(keywords) if word in text)
    expected_bonus = 0.5 if expected and expected in text else 0.0
    score = min(1.0, (hits / max(1, len(set(keywords)))) * 0.5 + expected_bonus)
    threshold = float(config.get("threshold", 0.5))
    verdict = "pass" if score >= threshold else "fail"
    judge = {
        "mock": True,
        "provider": "mock-judge",
        "score": round(score, 3),
        "verdict": verdict,
        "rationale": f"rubric keyword hits {hits}/{len(set(keywords))}, expected_answer_present={bool(expected_bonus)}",
        "rubric": rubric,
    }
    return Evaluation("llm_judge", verdict == "pass", round(score, 3), judge["rationale"], judge)


REGISTRY = {
    "exact_match": exact_match,
    "contains": contains,
    "regex": regex,
    "json_valid": json_valid,
    "tool_error": tool_error,
    "llm_judge": mock_judge,
}


def evaluate(names: list[str], evaluators: dict[str, dict], case: dict, output: str) -> dict[str, Any]:
    evaluations = {}
    for name in names:
        spec = evaluators.get(name, {"kind": name, "config": {}})
        fn = REGISTRY.get(spec["kind"])
        if fn is None:
            evaluations[name] = Evaluation(name, False, 0.0, f"unknown evaluator kind {spec['kind']}").as_dict()
            continue
        evaluations[name] = fn(spec.get("config") or {}, case, output).as_dict()
    passed = all(e["passed"] for e in evaluations.values()) if evaluations else False
    mean = sum(e["score"] for e in evaluations.values()) / len(evaluations) if evaluations else 0.0
    return {"passed": passed, "score": round(mean, 3), "evaluations": evaluations}
