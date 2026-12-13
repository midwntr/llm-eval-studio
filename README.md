# llm-eval-studio

An LLM evaluation and observability platform: record traces and nested spans,
manage versioned datasets and prompts, run deterministic evaluators and a
labelled mock judge, compare experiments and block regressions with a CI gate.

**Intended user:** AI engineers who need reproducible evaluation evidence
before shipping a prompt or model change.

## What works

- Python SDK for traces with nested spans, token usage, latency and metadata.
- REST API for traces, datasets (versioned cases), evaluators and experiments.
- Redaction of secrets and PII before storage.
- Evaluators: exact match, contains, regex, JSON validity, tool-error detection
  and a clearly-labelled mock rubric judge.
- Experiment runner with pass rate, p50/p95 latency, token totals and evaluator
  pass rates; comparison against a baseline with regressions.
- CLI quality gate with real exit codes for CI, plus JSON/CSV export.
- React dashboard for experiments and regressions.
- 30 labelled cases including JSON, edge and tool-failure scenarios.

## Architecture

```mermaid
flowchart LR
  SDK[Python SDK] --> API[FastAPI]
  CLI[CLI gate] --> API
  UI[React UI] --> API
  API --> DB[(PostgreSQL / SQLite)]
  API --> RUN[Runner: mock model + evaluators]
  RUN --> DB
```

More detail: [docs/architecture.md](docs/architecture.md),
[docs/decisions.md](docs/decisions.md), measured numbers in
[docs/benchmark.md](docs/benchmark.md).

## Prerequisites

- Python 3.12 via [uv](https://docs.astral.sh/uv/)
- Node.js 20+ and npm for the dashboard
- Optional: Docker for the PostgreSQL compose stack

## Quickstart

```bash
make setup
make demo      # starts the real API, runs baseline + regressed prompts, shows gate exit codes
make test      # 10 tests
make lint
make api       # http://localhost:8000 (OpenAPI at /docs)
make ui        # http://localhost:5173
```

PostgreSQL:

```bash
docker compose up -d db
export EVAL_DATABASE_URL='postgresql+psycopg://evalstudio:evalstudio@localhost:5432/evalstudio'
make demo
```

The suite also runs against PostgreSQL 16.2 with
`uv run python scripts/test_postgres.py`.

## Demo walkthrough

`make demo`:

1. Starts the API on `127.0.0.1:8200` with a temporary SQLite database.
2. Seeds the 30-case labelled dataset and three evaluators.
3. Creates and runs a **baseline** prompt (v1) and a **regressed** prompt (v2).
4. Runs the real CLI gate (`--min-pass-rate 0.8`): baseline exits **0**,
   regressed exits **1**.
5. Runs the CLI comparison: 27 regressions, exit **1**.
6. Writes [docs/benchmark.md](docs/benchmark.md) with the measured summary.

Measured (this machine, mock model/judge): baseline pass rate **1.000**,
regressed **0.100**, p50/p95 latency 27.8/152.0 ms and 26.4/149.2 ms, tokens
353/148 and 323/76.

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/traces` | Record a trace with spans (redacted) |
| GET | `/traces` | List recent traces |
| POST | `/datasets` | Create a versioned dataset with cases |
| GET | `/datasets`, `/datasets/{id}` | List / fetch datasets |
| POST | `/evaluators` | Register or update an evaluator |
| POST | `/experiments` | Create an experiment (dataset, prompt, model, evaluators) |
| GET | `/experiments`, `/experiments/{id}` | List / detail with results |
| POST | `/experiments/{id}/run` | Execute and summarize |
| GET | `/experiments/{id}/compare?baseline_id=` | Regressions vs baseline |
| GET | `/experiments/{id}/export?format=json\|csv` | Export results |
| GET | `/health` | Liveness |

## Limitations

- The model and judge are deterministic mocks; no real LLM was evaluated.
- Judge agreement with human labels is not measured (mock judge).
- Latency is local HTTP/SQLite, not production latency.
- No authentication or multi-tenancy yet.
- UI is a single-page comparison view, not a full product.

## Next steps

- Add a real LLM judge adapter with structured output validation and measure
  judge agreement against human labels.
- Add per-case evaluator selection and dataset versioning diffs.
- Add auth, tenants and background experiment execution.

## License

MIT. See [LICENSE](LICENSE).
