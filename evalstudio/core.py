from __future__ import annotations

import statistics
import uuid
from dataclasses import dataclass, field

from .evaluators import evaluate


def _id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:10]


@dataclass
class Case:
    id: str
    input: str
    expected: str | None
    category: str = "qa"


@dataclass
class Dataset:
    id: str
    name: str
    version: int
    cases: list[Case]


@dataclass
class Span:
    id: str
    name: str
    kind: str = "llm"
    input: str | None = None
    output: str | None = None
    error: str | None = None
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    parent_span_id: str | None = None


@dataclass
class Trace:
    id: str
    name: str
    prompt: str | None = None
    completion: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    spans: list[Span] = field(default_factory=list)


@dataclass
class Result:
    case_id: str
    input: str
    expected: str | None
    output: str
    passed: bool
    score: float
    scores: dict
    latency_ms: float
    input_tokens: int
    output_tokens: int


@dataclass
class Experiment:
    id: str
    name: str
    dataset_id: str
    prompt_version: str
    evaluator_names: list[str]
    results: list[Result] = field(default_factory=list)
    summary: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "dataset_id": self.dataset_id,
            "prompt_version": self.prompt_version,
            "evaluator_names": self.evaluator_names,
            "summary": self.summary,
            "results": [r.__dict__ for r in self.results],
        }


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    return round(ordered[max(0, min(len(ordered) - 1, int(round(pct / 100 * (len(ordered) - 1)))))], 2)


class EvalStore:
    """In-memory evaluation store. No database or external service is required."""

    def __init__(self) -> None:
        self.datasets: dict[str, Dataset] = {}
        self.experiments: dict[str, Experiment] = {}
        self.traces: dict[str, Trace] = {}
        self.evaluators: dict[str, dict] = {}

    def add_dataset(self, name: str, cases: list[dict], version: int = 1) -> Dataset:
        dataset = Dataset(
            id=_id("ds_"),
            name=name,
            version=version,
            cases=[Case(id=c.get("id") or f"case-{i + 1:02d}", input=c["input"], expected=c.get("expected"), category=c.get("category", "qa")) for i, c in enumerate(cases)],
        )
        self.datasets[dataset.id] = dataset
        return dataset

    def register_evaluator(self, name: str, kind: str, config: dict | None = None) -> dict:
        self.evaluators[name] = {"name": name, "kind": kind, "config": config or {}}
        return self.evaluators[name]

    def record_trace(self, name: str, prompt: str | None = None, completion: str | None = None, spans: list[dict] | None = None, input_tokens: int = 0, output_tokens: int = 0, latency_ms: float = 0.0) -> Trace:
        trace = Trace(
            id=_id("tr_"),
            name=name,
            prompt=prompt,
            completion=completion,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            latency_ms=latency_ms,
            spans=[Span(id=_id("sp_"), **span) for span in spans or []],
        )
        self.traces[trace.id] = trace
        return trace

    def add_experiment(self, name: str, dataset_id: str, prompt_version: str, evaluator_names: list[str]) -> Experiment:
        if dataset_id not in self.datasets:
            raise KeyError(f"dataset {dataset_id} not found")
        experiment = Experiment(
            id=_id("exp_"),
            name=name,
            dataset_id=dataset_id,
            prompt_version=prompt_version,
            evaluator_names=evaluator_names,
        )
        self.experiments[experiment.id] = experiment
        return experiment

    def run_experiment(self, experiment_id: str, outputs: dict[str, dict]) -> Experiment:
        experiment = self.experiments[experiment_id]
        dataset = self.datasets[experiment.dataset_id]
        evaluators = {name: self.evaluators.get(name, {"kind": name, "config": {}}) for name in experiment.evaluator_names}
        results = []
        for case in dataset.cases:
            recorded = outputs.get(case.id, {})
            output = str(recorded.get("output", ""))
            evaluation = evaluate(experiment.evaluator_names, evaluators, case.__dict__, output)
            results.append(
                Result(
                    case_id=case.id,
                    input=case.input,
                    expected=case.expected,
                    output=output,
                    passed=evaluation["passed"],
                    score=evaluation["score"],
                    scores=evaluation["evaluations"],
                    latency_ms=float(recorded.get("latency_ms", 0)),
                    input_tokens=int(recorded.get("input_tokens", 0)),
                    output_tokens=int(recorded.get("output_tokens", 0)),
                )
            )
        passed = sum(r.passed for r in results)
        total = len(results) or 1
        experiment.results = results
        experiment.summary = {
            "cases": len(results),
            "passed": passed,
            "pass_rate": round(passed / total, 3),
            "p50_latency_ms": _percentile([r.latency_ms for r in results], 50),
            "p95_latency_ms": _percentile([r.latency_ms for r in results], 95),
            "input_tokens": sum(r.input_tokens for r in results),
            "output_tokens": sum(r.output_tokens for r in results),
            "failed_cases": [r.case_id for r in results if not r.passed],
        }
        return experiment


def compare_experiments(baseline: Experiment, candidate: Experiment) -> dict:
    base = {r.case_id: r for r in baseline.results}
    regressions = [r.case_id for r in candidate.results if base.get(r.case_id) and base[r.case_id].passed and not r.passed]
    improvements = [r.case_id for r in candidate.results if base.get(r.case_id) and not base[r.case_id].passed and r.passed]
    return {
        "baseline": {"id": baseline.id, "pass_rate": baseline.summary.get("pass_rate")},
        "candidate": {"id": candidate.id, "pass_rate": candidate.summary.get("pass_rate")},
        "regressions": regressions,
        "regression_count": len(regressions),
        "improvements": improvements,
    }


def quality_gate(summary: dict, min_pass_rate: float = 0.9) -> int:
    """Return 0 when the gate passes, 1 when it fails."""
    return 0 if summary.get("pass_rate", 0) >= min_pass_rate else 1


def export_experiment(experiment: Experiment, fmt: str = "json") -> str:
    if fmt == "json":
        import json

        return json.dumps(experiment.as_dict(), indent=2)
    if fmt == "csv":
        import csv
        import io

        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=["case_id", "input", "expected", "output", "passed", "score", "latency_ms", "input_tokens", "output_tokens"])
        writer.writeheader()
        for result in experiment.results:
            writer.writerow({key: getattr(result, key) for key in writer.fieldnames})
        return buffer.getvalue()
    raise ValueError("format must be json or csv")


def percentile(values: list[float], pct: float) -> float:
    return _percentile(values, pct)


def median(values: list[float]) -> float:
    return statistics.median(values) if values else 0.0
