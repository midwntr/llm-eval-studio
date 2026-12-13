# Handoff

## Status: P02 complete, verified and published

Last updated: 2026-12-13

## Done

- Python SDK with nested spans; FastAPI for traces, datasets, evaluators,
  experiments, comparison and JSON/CSV export.
- Entities: Trace, Span, Dataset, Case, Evaluator, Experiment, Result.
- Recursive redaction before storage.
- Deterministic evaluators plus labelled mock judge; deterministic mock model.
- CLI gate/compare/export with real exit codes.
- 30 labelled cases (qa, json, edge, tool_failure).
- React/Vite dashboard (builds).
- 10 tests pass on SQLite and PostgreSQL 16.2; ruff clean.
- Real benchmark in `docs/benchmark.md`.

## Verified

```
uv sync --all-groups
uv run pytest                          # 10 passed
uv run ruff check .                    # clean
uv run python scripts/test_postgres.py  # 10 passed on PostgreSQL 16.2
uv run python scripts/demo.py
  baseline  pass_rate 1.000, gate exit 0
  regressed pass_rate 0.100, gate exit 1, compare exit 1 (27 regressions)
cd ui && npm run build                 # OK
```

Measured (mock model/judge, SQLite, local HTTP): baseline p50/p95 27.8/152.0 ms,
353 input / 148 output tokens; regressed 26.4/149.2 ms, 323/76 tokens.

## Limitations

- Mock model and mock judge; no real LLM evaluated and no judge-agreement
  measurement.
- Latency is local, not production.
- No auth/multi-tenancy.
- compose.yaml not executed (no running Docker daemon here).

## Next

- Published public at https://github.com/midwntr/llm-eval-studio; CI run 49100889373 passed (python + ui).
- Then P03 durable-job-engine (Go needs installing).
