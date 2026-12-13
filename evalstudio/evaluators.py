from __future__ import annotations

import json
import re


def exact_match(config: dict, case: dict, output: str) -> tuple[bool, float, str]:
    expected = (case.get("expected") or "").strip().lower()
    got = output.strip().lower()
    passed = bool(expected) and expected == got
    return passed, 1.0 if passed else 0.0, f"expected={expected!r} got={got!r}"


def contains(config: dict, case: dict, output: str) -> tuple[bool, float, str]:
    needles = config.get("values") or ([case["expected"]] if case.get("expected") else [])
    missing = [n for n in needles if str(n).lower() not in output.lower()]
    passed = not missing
    return passed, 1.0 if passed else 0.0, f"missing={missing}"


def regex(config: dict, case: dict, output: str) -> tuple[bool, float, str]:
    pattern = config.get("pattern", "")
    passed = bool(pattern) and re.search(pattern, output) is not None
    return passed, 1.0 if passed else 0.0, f"pattern={pattern!r} matched={passed}"


def json_valid(config: dict, case: dict, output: str) -> tuple[bool, float, str]:
    try:
        parsed = json.loads(output)
    except json.JSONDecodeError as exc:
        return False, 0.0, f"invalid JSON: {exc}"
    missing = [key for key in config.get("required_keys", []) if key not in parsed]
    passed = not missing
    return passed, 1.0 if passed else 0.0, f"missing_keys={missing}"


def tool_error(config: dict, case: dict, output: str) -> tuple[bool, float, str]:
    markers = config.get("markers", ["tool_error", "tool failed", "error:"])
    failed = any(marker in output.lower() for marker in markers)
    return not failed, 0.0 if failed else 1.0, f"tool_failure={failed}"


def rubric(config: dict, case: dict, output: str) -> tuple[bool, float, str]:
    """Deterministic rubric check: expected answer presence and minimum length."""
    expected = (case.get("expected") or "").lower()
    threshold = float(config.get("threshold", 0.5))
    min_words = int(config.get("min_words", 1))
    words = len(output.split())
    score = 0.0
    if expected and expected in output.lower():
        score += 0.5
    if words >= min_words:
        score += 0.3
    if not any(marker in output.lower() for marker in ("tool_error", "traceback")):
        score += 0.2
    score = round(min(score, 1.0), 3)
    return score >= threshold, score, f"rubric score={score} threshold={threshold} words={words}"


REGISTRY = {
    "exact_match": exact_match,
    "contains": contains,
    "regex": regex,
    "json_valid": json_valid,
    "tool_error": tool_error,
    "rubric": rubric,
}


def evaluate(names: list[str], evaluators: dict[str, dict], case: dict, output: str) -> dict:
    evaluations = {}
    for name in names:
        spec = evaluators.get(name, {"kind": name, "config": {}})
        fn = REGISTRY.get(spec["kind"])
        if fn is None:
            evaluations[name] = {"name": name, "passed": False, "score": 0.0, "reason": f"unknown evaluator kind {spec['kind']}"}
            continue
        passed, score, reason = fn(spec.get("config") or {}, case, output)
        evaluations[name] = {"name": name, "passed": passed, "score": score, "reason": reason}
    passed = all(item["passed"] for item in evaluations.values()) if evaluations else False
    mean = sum(item["score"] for item in evaluations.values()) / len(evaluations) if evaluations else 0.0
    return {"passed": passed, "score": round(mean, 3), "evaluations": evaluations}
