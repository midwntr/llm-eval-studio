# Benchmark: LLM eval studio

Measured by `make demo` on this machine. Deterministic mock model and mock judge;
these are not real LLM results.

## Dataset

- Cases: 30 (qa, json, tool_failure and edge labels)
- Evaluators: contains, tool_error, mock LLM judge (labelled `mock: true`)

## Results

| Run | Prompt version | Pass rate | p50 ms | p95 ms | Input tokens | Output tokens |
|---|---|---|---|---|---|---|
| baseline | v1 | 1.000 | 27.8 | 152.0 | 353 | 148 |
| regressed | v2 | 0.100 | 26.4 | 149.2 | 323 | 76 |

- Regressions vs baseline: 27
- Baseline gate (>= 0.8): pass
- Regressed gate (>= 0.8): fail

## Limitations

- The model and judge are deterministic mocks; no real model was called.
- Latency is local HTTP against SQLite, not production latency.
- Judge agreement with human labels is not measured because the judge is a mock.
