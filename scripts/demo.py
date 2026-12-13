"""End-to-end demo: seed 30 labelled cases, run a baseline and a regressed
prompt, and show the CLI quality gate passing then failing.

Starts the real API with uvicorn, calls it over HTTP and invokes the real CLI
entry point in-process so exit codes are genuine.
"""

from __future__ import annotations

import os
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn

WORK = Path(tempfile.mkdtemp(prefix="evalstudio-demo-"))
os.environ.setdefault("EVAL_DATABASE_URL", f"sqlite:///{WORK / 'demo.db'}")
os.environ.setdefault("EVAL_STUDIO_URL", "http://127.0.0.1:8200")

from evalstudio import cli  # noqa: E402
from evalstudio.api import app  # noqa: E402
from evalstudio.schemas import CASES, EVALUATORS  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def wait_ready(url: str, timeout: float = 10.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(url, timeout=0.5).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.1)
    raise RuntimeError("API did not become ready")


def main() -> None:
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8200, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    base = os.environ["EVAL_STUDIO_URL"]
    try:
        wait_ready(f"{base}/health")
        dataset = httpx.post(
            f"{base}/datasets", json={"name": "labelled-30", "cases": CASES}, timeout=20
        ).json()
        for evaluator in EVALUATORS:
            httpx.post(f"{base}/evaluators", json=evaluator, timeout=20)

        def make_experiment(name: str, version: str, prompt: str) -> dict:
            return httpx.post(
                f"{base}/experiments",
                json={
                    "name": name,
                    "dataset_id": dataset["id"],
                    "prompt_text": prompt,
                    "prompt_version": version,
                    "evaluator_names": ["contains", "tool_error", "judge"],
                },
                timeout=20,
            ).json()

        baseline = make_experiment("baseline", "v1", "Answer accurately and explain briefly.")
        regressed = make_experiment("regressed", "v2", "Be brief. Regressed prompt.")
        for experiment in (baseline, regressed):
            httpx.post(f"{base}/experiments/{experiment['id']}/run", timeout=60)

        for label, experiment, gate in (
            ("baseline", baseline, 0.8),
            ("regressed", regressed, 0.8),
        ):
            print(f"\n=== {label} prompt (gate {gate}) ===")
            code = cli.main(
                ["gate", "--experiment", experiment["id"], "--min-pass-rate", str(gate)]
            )
            print(f"CLI exit code: {code}")

        code = cli.main(
            ["compare", "--experiment", regressed["id"], "--baseline", baseline["id"]]
        )
        print(f"compare exit code: {code}")

        base_summary = httpx.get(f"{base}/experiments/{baseline['id']}", timeout=20).json()["summary"]
        reg_summary = httpx.get(f"{base}/experiments/{regressed['id']}", timeout=20).json()["summary"]
        comparison = httpx.get(
            f"{base}/experiments/{regressed['id']}/compare?baseline_id={baseline['id']}", timeout=20
        ).json()

        lines = [
            "# Benchmark: LLM eval studio",
            "",
            "Measured by `make demo` on this machine. Deterministic mock model and mock judge;",
            "these are not real LLM results.",
            "",
            "## Dataset",
            "",
            f"- Cases: {len(CASES)} (qa, json, tool_failure and edge labels)",
            "- Evaluators: contains, tool_error, mock LLM judge (labelled `mock: true`)",
            "",
            "## Results",
            "",
            "| Run | Prompt version | Pass rate | p50 ms | p95 ms | Input tokens | Output tokens |",
            "|---|---|---|---|---|---|---|",
            f"| baseline | v1 | {base_summary['pass_rate']:.3f} | {base_summary['p50_latency_ms']} | "
            f"{base_summary['p95_latency_ms']} | {base_summary['input_tokens']} | {base_summary['output_tokens']} |",
            f"| regressed | v2 | {reg_summary['pass_rate']:.3f} | {reg_summary['p50_latency_ms']} | "
            f"{reg_summary['p95_latency_ms']} | {reg_summary['input_tokens']} | {reg_summary['output_tokens']} |",
            "",
            f"- Regressions vs baseline: {comparison['regression_count']}",
            f"- Baseline gate (>= 0.8): {'pass' if base_summary['pass_rate'] >= 0.8 else 'fail'}",
            f"- Regressed gate (>= 0.8): {'pass' if reg_summary['pass_rate'] >= 0.8 else 'fail'}",
            "",
            "## Limitations",
            "",
            "- The model and judge are deterministic mocks; no real model was called.",
            "- Latency is local HTTP against SQLite, not production latency.",
            "- Judge agreement with human labels is not measured because the judge is a mock.",
            "",
        ]
        (ROOT / "docs" / "benchmark.md").write_text("\n".join(lines), encoding="utf-8")
        print("\n".join(lines[-10:]))
    finally:
        server.should_exit = True
        time.sleep(0.3)


if __name__ == "__main__":
    main()
