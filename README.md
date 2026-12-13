# LLM Eval Studio

An evaluation and observability platform for recorded LLM outputs. It records traces with nested spans, manages versioned datasets, runs deterministic evaluators, compares prompt versions and fails a CI gate on regressions.

## Why

Prompt changes are easy to ship and hard to judge. This project makes the evidence explicit: every experiment stores one result per labelled case, a pass rate, latency percentiles, token totals and the exact failed cases. A gate turns that into an exit code instead of a dashboard opinion.

## Architecture

```text
recorded outputs + dataset (30 labelled cases)
        |
        v
evaluators (contains, tool_error, rubric)
        |
        v
experiment results -> pass rate, p50/p95 latency, token totals
        |
        +--> comparison with baseline -> regressions
        |
        v
CI gate (exit code) and JSON/CSV export

traces + nested spans --> in-memory store --> HTTP API (optional)
```

The store is in memory, so the demo, tests and evals need no external service. The HTTP API is optional and uses FastAPI.

## Quickstart

No third-party packages are required for the core, tests and evals.

```bash
python3 -m unittest discover -s tests -v
python3 evals/run_evals.py
python3 -m evalstudio.cli demo
```

The optional HTTP API:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m evalstudio.cli serve
```

## What it does

- Records traces with nested spans, token usage and latency.
- Registers datasets of labelled cases and named evaluators.
- Runs an experiment over a dataset from recorded outputs and stores per-case results.
- Computes pass rate, p50/p95 latency, token totals and failed case IDs.
- Compares a candidate experiment against a baseline and lists regressions.
- Exports JSON or CSV.
- Fails the CI gate when the pass rate drops below a threshold.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/traces` | Record a trace with spans |
| POST | `/datasets` | Create a dataset with cases |
| POST | `/evaluators` | Register an evaluator |
| POST | `/experiments` | Create an experiment |
| POST | `/experiments/{id}/run` | Evaluate recorded outputs |
| GET | `/experiments/{id}` | Results and summary |
| GET | `/experiments/{id}/compare?baseline_id=` | Regression comparison |
| GET | `/experiments/{id}/export?format=json\|csv` | Export |
| GET | `/health` | Liveness |

## Results

Measured with `python3 evals/run_evals.py` on the 30-case labelled dataset:

- Baseline prompt: pass rate 1.000, p50 54.0 ms, p95 68.0 ms, 1035 input / 148 output tokens.
- Regressed prompt: pass rate 0.400, p50 72.0 ms, p95 93.0 ms, 1035 input / 90 output tokens.
- Regressions detected: 18. Gate: baseline exits 0, regressed exits 1.

## Limitations

- The dataset is small and synthetic; recorded outputs are fixed fixtures, not live model traffic.
- The rubric evaluator is a deterministic heuristic, not a learned judge.
- Latency is the recorded fixture latency, not production latency.
- The store is in memory and has no authentication.

## License

MIT. See [LICENSE](LICENSE).
