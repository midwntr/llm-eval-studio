from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import get_session, init_db
from .models import Case, Dataset, Evaluator, Experiment, Result, Span, Trace
from .redaction import redact
from .runner import compare_results, run_experiment
from .schemas import DatasetIn, EvaluatorIn, ExperimentIn, TraceIn


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="LLM Eval Studio",
    version="0.1.0",
    description="Record LLM traces, manage datasets and prompts, run evaluators and compare experiments.",
    lifespan=lifespan,
)


def iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def span_dict(span: Span) -> dict:
    return {
        "id": span.id,
        "trace_id": span.trace_id,
        "parent_span_id": span.parent_span_id,
        "name": span.name,
        "kind": span.kind,
        "input": span.input,
        "output": span.output,
        "latency_ms": span.latency_ms,
        "input_tokens": span.input_tokens,
        "output_tokens": span.output_tokens,
        "error": span.error,
        "created_at": iso(span.created_at),
    }


def trace_dict(trace: Trace, spans: list[Span] | None = None) -> dict:
    data = {
        "id": trace.id,
        "name": trace.name,
        "model": trace.model,
        "prompt": trace.prompt,
        "completion": trace.completion,
        "input_tokens": trace.input_tokens,
        "output_tokens": trace.output_tokens,
        "latency_ms": trace.latency_ms,
        "metadata": trace.meta,
        "created_at": iso(trace.created_at),
    }
    if spans is not None:
        data["spans"] = [span_dict(s) for s in spans]
    return data


def case_dict(case: Case) -> dict:
    return {
        "id": case.id,
        "input": case.input,
        "expected": case.expected,
        "labels": case.labels,
        "metadata": case.meta,
    }


def dataset_dict(dataset: Dataset, cases: list[Case] | None = None) -> dict:
    data = {
        "id": dataset.id,
        "name": dataset.name,
        "version": dataset.version,
        "description": dataset.description,
        "created_at": iso(dataset.created_at),
    }
    if cases is not None:
        data["cases"] = [case_dict(c) for c in cases]
    return data


def result_dict(result: Result, case: Case | None = None) -> dict:
    return {
        "id": result.id,
        "case_id": result.case_id,
        "input": case.input if case else None,
        "expected": case.expected if case else None,
        "output": result.output,
        "passed": result.passed,
        "scores": result.scores,
        "latency_ms": result.latency_ms,
        "input_tokens": result.input_tokens,
        "output_tokens": result.output_tokens,
        "error": result.error,
        "trace_id": result.trace_id,
    }


def experiment_dict(session: Session, experiment: Experiment, detail: bool = False) -> dict:
    data = {
        "id": experiment.id,
        "name": experiment.name,
        "dataset_id": experiment.dataset_id,
        "prompt_name": experiment.prompt_name,
        "prompt_version": experiment.prompt_version,
        "prompt_text": experiment.prompt_text,
        "model": experiment.model,
        "evaluator_names": experiment.evaluator_names,
        "status": experiment.status,
        "created_at": iso(experiment.created_at),
        "completed_at": iso(experiment.completed_at),
        "summary": experiment.summary,
    }
    if detail:
        results = list(session.scalars(select(Result).where(Result.experiment_id == experiment.id)))
        cases = {c.id: c for c in session.scalars(select(Case).where(Case.id.in_([r.case_id for r in results])))}
        data["results"] = [result_dict(r, cases.get(r.case_id)) for r in results]
    return data


def _get_experiment(session: Session, experiment_id: str) -> Experiment:
    experiment = session.get(Experiment, experiment_id)
    if not experiment:
        raise HTTPException(status_code=404, detail="experiment not found")
    return experiment


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/traces", status_code=201)
def create_trace(payload: TraceIn, session: Session = Depends(get_session)) -> dict:
    data = redact(payload.model_dump())
    spans = data.pop("spans", [])
    data["meta"] = data.pop("metadata", {})
    trace = Trace(**data)
    session.add(trace)
    session.flush()
    saved = []
    for span in spans:
        span.pop("id", None)
        saved.append(Span(trace_id=trace.id, **span))
        session.add(saved[-1])
    session.commit()
    session.refresh(trace)
    return trace_dict(trace, saved)


@app.get("/traces")
def list_traces(limit: int = Query(50, ge=1, le=200), session: Session = Depends(get_session)) -> list[dict]:
    traces = session.scalars(select(Trace).order_by(Trace.created_at.desc()).limit(limit))
    return [trace_dict(t) for t in traces]


@app.post("/datasets", status_code=201)
def create_dataset(payload: DatasetIn, session: Session = Depends(get_session)) -> dict:
    data = redact(payload.model_dump())
    cases = data.pop("cases")
    dataset = Dataset(**data)
    session.add(dataset)
    session.flush()
    saved = []
    for item in cases:
        item["meta"] = item.pop("metadata", {})
        saved.append(Case(dataset_id=dataset.id, **item))
        session.add(saved[-1])
    session.commit()
    return dataset_dict(dataset, saved)


@app.get("/datasets")
def list_datasets(session: Session = Depends(get_session)) -> list[dict]:
    return [dataset_dict(d) for d in session.scalars(select(Dataset).order_by(Dataset.created_at.desc()))]


@app.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: str, session: Session = Depends(get_session)) -> dict:
    dataset = session.get(Dataset, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="dataset not found")
    cases = list(session.scalars(select(Case).where(Case.dataset_id == dataset.id)))
    return dataset_dict(dataset, cases)


@app.post("/evaluators", status_code=201)
def create_evaluator(payload: EvaluatorIn, session: Session = Depends(get_session)) -> dict:
    existing = session.scalar(select(Evaluator).where(Evaluator.name == payload.name))
    if existing:
        existing.kind = payload.kind
        existing.config = payload.config
        session.commit()
        return {"id": existing.id, "name": existing.name, "kind": existing.kind, "config": existing.config}
    evaluator = Evaluator(name=payload.name, kind=payload.kind, config=payload.config)
    session.add(evaluator)
    session.commit()
    return {"id": evaluator.id, "name": evaluator.name, "kind": evaluator.kind, "config": evaluator.config}


@app.get("/evaluators")
def list_evaluators(session: Session = Depends(get_session)) -> list[dict]:
    rows = session.scalars(select(Evaluator).order_by(Evaluator.name))
    return [{"id": e.id, "name": e.name, "kind": e.kind, "config": e.config} for e in rows]


@app.post("/experiments", status_code=201)
def create_experiment(payload: ExperimentIn, session: Session = Depends(get_session)) -> dict:
    if not session.get(Dataset, payload.dataset_id):
        raise HTTPException(status_code=404, detail="dataset not found")
    data = payload.model_dump()
    data["prompt_text"] = redact(data["prompt_text"])
    experiment = Experiment(**data)
    session.add(experiment)
    session.commit()
    return experiment_dict(session, experiment)


@app.get("/experiments")
def list_experiments(
    dataset_id: str | None = Query(None), session: Session = Depends(get_session)
) -> list[dict]:
    query = select(Experiment).order_by(Experiment.created_at.desc())
    if dataset_id:
        query = query.where(Experiment.dataset_id == dataset_id)
    return [experiment_dict(session, e) for e in session.scalars(query)]


@app.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: str, session: Session = Depends(get_session)) -> dict:
    return experiment_dict(session, _get_experiment(session, experiment_id), detail=True)


@app.post("/experiments/{experiment_id}/run")
def run(experiment_id: str, session: Session = Depends(get_session)) -> dict:
    experiment = _get_experiment(session, experiment_id)
    run_experiment(session, experiment)
    session.commit()
    return experiment_dict(session, experiment, detail=True)


@app.get("/experiments/{experiment_id}/compare")
def compare(
    experiment_id: str,
    baseline_id: str = Query(...),
    session: Session = Depends(get_session),
) -> dict:
    candidate = _get_experiment(session, experiment_id)
    baseline = _get_experiment(session, baseline_id)
    return compare_results(session, baseline, candidate)


@app.get("/experiments/{experiment_id}/export")
def export(
    experiment_id: str,
    format: str = Query("json", pattern="^(json|csv)$"),
    session: Session = Depends(get_session),
) -> Response:
    experiment = _get_experiment(session, experiment_id)
    data = experiment_dict(session, experiment, detail=True)
    if format == "json":
        import json

        return Response(json.dumps(data, indent=2), media_type="application/json")
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=["case_id", "input", "expected", "output", "passed", "latency_ms", "input_tokens", "output_tokens"],
    )
    writer.writeheader()
    for result in data["results"]:
        writer.writerow({key: result.get(key) for key in writer.fieldnames})
    return Response(buffer.getvalue(), media_type="text/csv")
