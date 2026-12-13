# Architecture

```mermaid
flowchart LR
  SDK[Python SDK] -->|POST /traces| API[FastAPI]
  API --> DB[(PostgreSQL / SQLite)]
  CLI[eval-studio CLI] -->|gate / compare / export| API
  API --> RUN[Experiment runner]
  RUN --> MODEL[Mock model<br/>labelled]
  RUN --> EVAL[Evaluators<br/>deterministic + mock judge]
  RUN --> DB
  UI[React dashboard] --> API
```

## Components

| Component | Location | Responsibility |
|---|---|---|
| API | `src/evalstudio/api.py` | Traces, datasets, evaluators, experiments, exports |
| Models | `src/evalstudio/models.py` | Trace, Span, Dataset, Case, Evaluator, Experiment, Result |
| SDK | `src/evalstudio/sdk.py` | Nested span recorder that posts traces |
| Runner | `src/evalstudio/runner.py` | Executes experiments, aggregates summaries, compares runs |
| Evaluators | `src/evalstudio/evaluators.py` | exact_match, contains, regex, json_valid, tool_error, mock judge |
| Redaction | `src/evalstudio/redaction.py` | Recursive key/pattern redaction before storage |
| CLI | `src/evalstudio/cli.py` | CI gates with exit codes, comparison, JSON/CSV export |
| UI | `ui/` | Experiment list, comparison and regression view |

## Data flow

1. The SDK records a trace with nested spans and posts it to `/traces`.
2. The API redacts secrets/PII, stores the trace and spans.
3. A dataset (with labelled cases) and evaluators are registered.
4. An experiment pins a dataset, prompt version, model and evaluator set.
5. Running the experiment produces one result per case, a trace per case and a
   summary (pass rate, p50/p95 latency, token totals, evaluator pass rates).
6. The CLI reads the summary and exits non-zero when the pass-rate gate fails or
   when a comparison against a baseline finds regressions.

## Honesty boundaries

- The model and judge are deterministic mocks and are labelled as such in
  summaries (`mock_judge_used`, `mock_model` metadata).
- No real LLM is called by default; the optional provider settings are not used
  by the runner yet and are documented as such.
- Latency is local HTTP/SQLite in the demo, not production latency.
