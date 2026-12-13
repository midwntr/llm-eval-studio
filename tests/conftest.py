from __future__ import annotations

import os
import tempfile

_TMP = tempfile.mkdtemp(prefix="evalstudio-tests-")
os.environ.setdefault("EVAL_DATABASE_URL", f"sqlite:///{_TMP}/test.db")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from evalstudio.api import app  # noqa: E402
from evalstudio.db import Base, engine, init_db  # noqa: E402
from evalstudio.schemas import CASES, EVALUATORS  # noqa: E402


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    init_db()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def seeded(client):
    dataset = client.post(
        "/datasets",
        json={"name": "labelled-30", "description": "30 labelled cases", "cases": CASES},
    ).json()
    for evaluator in EVALUATORS:
        client.post("/evaluators", json=evaluator)
    experiment = client.post(
        "/experiments",
        json={
            "name": "baseline",
            "dataset_id": dataset["id"],
            "prompt_text": "Answer accurately and explain briefly.",
            "prompt_version": "v1",
            "evaluator_names": ["contains", "tool_error", "judge"],
        },
    ).json()
    return {"dataset": dataset, "experiment": experiment}
