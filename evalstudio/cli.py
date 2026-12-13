from __future__ import annotations

import argparse

from .core import EvalStore, compare_experiments, quality_gate
from .data import CASES, EVALUATORS, recorded_outputs


def build_demo():
    store = EvalStore()
    dataset = store.add_dataset("labelled-30", CASES)
    for evaluator in EVALUATORS:
        store.register_evaluator(evaluator["name"], evaluator["kind"], evaluator["config"])
    names = ["contains", "tool_error", "rubric"]
    baseline = store.add_experiment("baseline", dataset.id, "v1", names)
    regressed = store.add_experiment("regressed", dataset.id, "v2", names)
    store.run_experiment(baseline.id, recorded_outputs(False))
    store.run_experiment(regressed.id, recorded_outputs(True))
    return store, baseline, regressed


def demo() -> int:
    store, baseline, regressed = build_demo()
    for experiment in (baseline, regressed):
        summary = experiment.summary
        print(
            f"{experiment.name} ({experiment.prompt_version}): pass_rate={summary['pass_rate']} "
            f"p50={summary['p50_latency_ms']}ms p95={summary['p95_latency_ms']}ms "
            f"tokens={summary['input_tokens']}/{summary['output_tokens']} "
            f"gate_exit={quality_gate(summary)}"
        )
    comparison = compare_experiments(baseline, regressed)
    print(f"regressions vs baseline: {comparison['regression_count']}")
    trace = store.record_trace(
        "demo-trace",
        prompt="What is the capital of France?",
        completion="The answer is Paris.",
        spans=[{"name": "llm.call", "output": "Paris", "input_tokens": 12, "output_tokens": 4, "latency_ms": 31.0}],
        input_tokens=12,
        output_tokens=4,
        latency_ms=31.0,
    )
    print(f"recorded trace {trace.id} with {len(trace.spans)} span(s)")
    return 0


def serve(host: str, port: int) -> None:
    import uvicorn

    uvicorn.run("evalstudio.api:app", host=host, port=port)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eval-studio")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="run baseline and regressed evaluations")
    serve_parser = sub.add_parser("serve", help="run the HTTP API")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    if args.command == "demo":
        return demo()
    serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
