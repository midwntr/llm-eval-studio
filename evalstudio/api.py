from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from .core import EvalStore, compare_experiments, export_experiment
from .redaction import redact

app = FastAPI(title="LLM Eval Studio", version="0.2.0")
store = EvalStore()


class TraceRequest(BaseModel):
    name: str = Field(min_length=1)
    prompt: str | None = None
    completion: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0
    spans: list[dict] = []


class DatasetRequest(BaseModel):
    name: str
    version: int = 1
    cases: list[dict]


class EvaluatorRequest(BaseModel):
    name: str
    kind: str
    config: dict = {}


class ExperimentRequest(BaseModel):
    name: str
    dataset_id: str
    prompt_version: str = "v1"
    evaluator_names: list[str]


class RunRequest(BaseModel):
    outputs: dict[str, Any]


def _experiment(experiment_id: str):
    experiment = store.experiments.get(experiment_id)
    if experiment is None:
        raise HTTPException(status_code=404, detail="experiment not found")
    return experiment


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/traces", status_code=201)
def record_trace(payload: TraceRequest) -> dict:
    data = redact(payload.model_dump())
    trace = store.record_trace(**data)
    return {"id": trace.id, "name": trace.name, "spans": [s.__dict__ for s in trace.spans]}


@app.get("/traces")
def list_traces() -> list[dict]:
    return [
        {"id": t.id, "name": t.name, "spans": len(t.spans), "input_tokens": t.input_tokens, "output_tokens": t.output_tokens}
        for t in store.traces.values()
    ]


@app.post("/datasets", status_code=201)
def create_dataset(payload: DatasetRequest) -> dict:
    dataset = store.add_dataset(payload.name, [redact(case) for case in payload.cases], payload.version)
    return {"id": dataset.id, "name": dataset.name, "version": dataset.version, "cases": len(dataset.cases)}


@app.get("/datasets")
def list_datasets() -> list[dict]:
    return [{"id": d.id, "name": d.name, "version": d.version, "cases": len(d.cases)} for d in store.datasets.values()]


@app.post("/evaluators", status_code=201)
def create_evaluator(payload: EvaluatorRequest) -> dict:
    return store.register_evaluator(payload.name, payload.kind, payload.config)


@app.post("/experiments", status_code=201)
def create_experiment(payload: ExperimentRequest) -> dict:
    try:
        experiment = store.add_experiment(payload.name, payload.dataset_id, payload.prompt_version, payload.evaluator_names)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return experiment.as_dict()


@app.get("/experiments")
def list_experiments() -> list[dict]:
    return [e.as_dict() for e in store.experiments.values()]


@app.get("/experiments/{experiment_id}")
def get_experiment(experiment_id: str) -> dict:
    return _experiment(experiment_id).as_dict()


@app.post("/experiments/{experiment_id}/run")
def run_experiment(experiment_id: str, payload: RunRequest) -> dict:
    outputs = {key: value if isinstance(value, dict) else {"output": value} for key, value in payload.outputs.items()}
    return store.run_experiment(_experiment(experiment_id).id, outputs).as_dict()


@app.get("/experiments/{experiment_id}/compare")
def compare(experiment_id: str, baseline_id: str) -> dict:
    return compare_experiments(_experiment(baseline_id), _experiment(experiment_id))


@app.get("/experiments/{experiment_id}/export")
def export(experiment_id: str, format: str = "json") -> PlainTextResponse:
    try:
        body = export_experiment(_experiment(experiment_id), format)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    media = "application/json" if format == "json" else "text/csv"
    return PlainTextResponse(body, media_type=media)
