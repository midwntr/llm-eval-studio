from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from .evaluators import evaluate
from .mock_model import MockModel
from .models import Case, Evaluator, Experiment, Result, Span, Trace, utcnow
from .redaction import redact


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round(pct / 100 * (len(ordered) - 1)))))
    return round(ordered[index], 2)


def run_experiment(session: Session, experiment: Experiment) -> Experiment:
    cases = list(
        session.scalars(
            select(Case).where(Case.dataset_id == experiment.dataset_id).order_by(Case.id)
        )
    )
    evaluator_rows = list(
        session.scalars(select(Evaluator).where(Evaluator.name.in_(experiment.evaluator_names)))
    )
    evaluators = {e.name: {"kind": e.kind, "config": e.config} for e in evaluator_rows}
    model = MockModel()
    experiment.status = "running"
    session.flush()

    latencies: list[float] = []
    input_tokens = 0
    output_tokens = 0
    passed = 0
    evaluator_passes: dict[str, int] = {name: 0 for name in experiment.evaluator_names}
    mock_judge_used = False

    for case in cases:
        case_dict = {
            "input": case.input,
            "expected": case.expected,
            "labels": case.labels,
            "metadata": case.meta,
        }
        generated = model.generate(experiment.prompt_text, case_dict)
        output = generated["output"]
        trace = Trace(
            name=f"experiment:{experiment.name}",
            model=generated["model"],
            prompt=experiment.prompt_text,
            completion=redact(output),
            input_tokens=generated["input_tokens"],
            output_tokens=generated["output_tokens"],
            latency_ms=generated["latency_ms"],
            meta={"experiment_id": experiment.id, "case_id": case.id, "mock_model": True},
        )
        session.add(trace)
        session.flush()
        category = (case.labels or {}).get("category")
        if category == "tool_failure":
            session.add(
                Span(
                    trace_id=trace.id,
                    name="inventory.lookup",
                    kind="tool",
                    input=case.input,
                    output=output,
                    latency_ms=round(generated["latency_ms"] * 0.6, 2),
                    error="upstream timeout" if "tool_error" in output else None,
                )
            )
        evaluation = evaluate(list(experiment.evaluator_names), evaluators, case_dict, output)
        for name, item in evaluation["evaluations"].items():
            evaluator_passes[name] = evaluator_passes.get(name, 0) + int(item["passed"])
            if (item.get("judge") or {}).get("mock"):
                mock_judge_used = True
        session.add(
            Result(
                experiment_id=experiment.id,
                case_id=case.id,
                output=redact(output),
                latency_ms=generated["latency_ms"],
                input_tokens=generated["input_tokens"],
                output_tokens=generated["output_tokens"],
                scores=evaluation["evaluations"],
                passed=evaluation["passed"],
                trace_id=trace.id,
            )
        )
        passed += int(evaluation["passed"])
        latencies.append(generated["latency_ms"])
        input_tokens += generated["input_tokens"]
        output_tokens += generated["output_tokens"]

    total = len(cases) or 1
    experiment.status = "completed"
    experiment.completed_at = utcnow()
    experiment.summary = {
        "cases": len(cases),
        "passed": passed,
        "pass_rate": round(passed / total, 3),
        "p50_latency_ms": _percentile(latencies, 50),
        "p95_latency_ms": _percentile(latencies, 95),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "evaluator_pass_rates": {
            name: round(count / total, 3) for name, count in evaluator_passes.items()
        },
        "mock_judge_used": mock_judge_used,
        "model": model.name,
    }
    session.flush()
    return experiment


def compare_results(session: Session, baseline: Experiment, candidate: Experiment) -> dict:
    def by_case(experiment: Experiment) -> dict[str, Result]:
        rows = session.scalars(select(Result).where(Result.experiment_id == experiment.id))
        return {r.case_id: r for r in rows}

    base = by_case(baseline)
    cand = by_case(candidate)
    regressions = [
        case_id for case_id, result in cand.items() if base.get(case_id) and base[case_id].passed and not result.passed
    ]
    improvements = [
        case_id for case_id, result in cand.items() if base.get(case_id) and not base[case_id].passed and result.passed
    ]
    return {
        "baseline": {"id": baseline.id, "pass_rate": (baseline.summary or {}).get("pass_rate")},
        "candidate": {"id": candidate.id, "pass_rate": (candidate.summary or {}).get("pass_rate")},
        "regressions": regressions,
        "regression_count": len(regressions),
        "improvements": improvements,
        "improvement_count": len(improvements),
    }
