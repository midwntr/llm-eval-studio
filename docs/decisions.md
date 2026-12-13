# Decisions

## ADR-001: SQLite locally, PostgreSQL in compose and CI

The specification requires PostgreSQL. This environment has no running Docker
daemon or PostgreSQL server, so the local default is SQLite while compose and CI
use PostgreSQL 16. The suite is also verified against real PostgreSQL via
`pgserver` (`scripts/test_postgres.py`). Portable SQLAlchemy types only.

## ADR-002: Deterministic mock model and mock judge

Experiments must be reproducible without paid services. `MockModel` produces
deterministic outputs from the prompt and case; the judge is a rubric-based mock
that returns structured JSON with `mock: true`. Neither is presented as an LLM.

## ADR-003: Evidence-first redaction

Trace prompts/completions, span I/O, dataset text and experiment prompts pass
through recursive redaction (sensitive keys, bearer tokens, API-key prefixes,
emails) before storage. The raw values never reach the database.

## ADR-004: CI gate is an exit code, not a dashboard warning

`eval-studio gate --experiment ID --min-pass-rate 0.8 [--baseline ID]` exits 1
when the pass rate is below the gate or when the candidate regresses cases that
passed in the baseline, so a pipeline can block a merge.

## ADR-005: Labelled 30-case dataset

The dataset covers qa, json, edge and tool_failure categories. The regressed
prompt produces truncated answers, invalid JSON and raw tool errors, giving both
incorrect answers and tool failures to evaluate against.
