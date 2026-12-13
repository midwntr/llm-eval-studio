"""CLI with CI-friendly exit codes for quality gates and exports."""

from __future__ import annotations

import argparse
import json
import os
import sys

import httpx


def _base_url() -> str:
    return os.environ.get("EVAL_STUDIO_URL", "http://localhost:8000").rstrip("/")


def _get(path: str) -> dict:
    response = httpx.get(f"{_base_url()}{path}", timeout=20)
    response.raise_for_status()
    return response.json()


def cmd_gate(args: argparse.Namespace) -> int:
    experiment = _get(f"/experiments/{args.experiment}")
    summary = experiment.get("summary") or {}
    pass_rate = summary.get("pass_rate")
    problems = []
    if pass_rate is None:
        problems.append("experiment has not been run")
        pass_rate = 0.0
    if pass_rate < args.min_pass_rate:
        problems.append(f"pass rate {pass_rate:.3f} < gate {args.min_pass_rate:.3f}")
    if args.baseline:
        comparison = _get(
            f"/experiments/{args.experiment}/compare?baseline_id={args.baseline}"
        )
        if comparison["regression_count"]:
            problems.append(f"{comparison['regression_count']} regression(s) vs {args.baseline}")
    print(
        json.dumps(
            {
                "experiment": args.experiment,
                "pass_rate": pass_rate,
                "p50_latency_ms": summary.get("p50_latency_ms"),
                "p95_latency_ms": summary.get("p95_latency_ms"),
                "tokens": {
                    "input": summary.get("input_tokens"),
                    "output": summary.get("output_tokens"),
                },
                "mock_judge_used": summary.get("mock_judge_used"),
                "problems": problems,
                "gate": "fail" if problems else "pass",
            },
            indent=2,
        )
    )
    return 1 if problems else 0


def cmd_compare(args: argparse.Namespace) -> int:
    comparison = _get(f"/experiments/{args.experiment}/compare?baseline_id={args.baseline}")
    print(json.dumps(comparison, indent=2))
    return 1 if comparison["regression_count"] else 0


def cmd_export(args: argparse.Namespace) -> int:
    response = httpx.get(
        f"{_base_url()}/experiments/{args.experiment}/export?format={args.format}", timeout=20
    )
    response.raise_for_status()
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(response.text)
        print(f"wrote {args.output}")
    else:
        print(response.text)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eval-studio", description="LLM eval studio CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    gate = sub.add_parser("gate", help="exit non-zero when a quality gate fails")
    gate.add_argument("--experiment", required=True)
    gate.add_argument("--baseline")
    gate.add_argument("--min-pass-rate", type=float, default=0.8)
    gate.set_defaults(func=cmd_gate)

    compare = sub.add_parser("compare", help="compare an experiment against a baseline")
    compare.add_argument("--experiment", required=True)
    compare.add_argument("--baseline", required=True)
    compare.set_defaults(func=cmd_compare)

    export = sub.add_parser("export", help="export experiment results")
    export.add_argument("--experiment", required=True)
    export.add_argument("--format", choices=["json", "csv"], default="json")
    export.add_argument("--output")
    export.set_defaults(func=cmd_export)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
