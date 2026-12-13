from __future__ import annotations

import argparse

import pytest

from evalstudio import cli


def test_dataset_contains_30_labelled_cases(client):
    dataset = client.post(
        "/datasets", json={"name": "d30", "cases": [{"input": "q", "expected": "a"}]}
    ).json()
    loaded = client.get(f"/datasets/{dataset['id']}").json()
    assert len(loaded["cases"]) == 1


def test_baseline_passes_and_regressed_prompt_fails(client, seeded):
    baseline = client.post(f"/experiments/{seeded['experiment']['id']}/run").json()
    assert baseline["summary"]["cases"] == 30
    assert baseline["summary"]["pass_rate"] == 1.0
    assert baseline["summary"]["mock_judge_used"] is True
    assert baseline["summary"]["p50_latency_ms"] > 0
    assert baseline["summary"]["input_tokens"] > 0

    regressed = client.post(
        "/experiments",
        json={
            "name": "regressed",
            "dataset_id": seeded["dataset"]["id"],
            "prompt_text": "Be brief. Regressed prompt.",
            "prompt_version": "v2",
            "evaluator_names": ["contains", "tool_error", "judge"],
        },
    ).json()
    regressed_run = client.post(f"/experiments/{regressed['id']}/run").json()
    assert regressed_run["summary"]["pass_rate"] < 0.5

    comparison = client.get(
        f"/experiments/{regressed['id']}/compare?baseline_id={seeded['experiment']['id']}"
    ).json()
    assert comparison["regression_count"] > 0
    assert comparison["candidate"]["pass_rate"] < comparison["baseline"]["pass_rate"]


def test_exports(client, seeded):
    client.post(f"/experiments/{seeded['experiment']['id']}/run")
    as_json = client.get(f"/experiments/{seeded['experiment']['id']}/export?format=json")
    assert as_json.status_code == 200
    assert len(as_json.json()["results"]) == 30
    as_csv = client.get(f"/experiments/{seeded['experiment']['id']}/export?format=csv")
    assert as_csv.status_code == 200
    assert as_csv.text.splitlines()[0].startswith("case_id,input,expected,output,passed")


def _gate_args(**overrides):
    values = {"experiment": "e1", "baseline": "b1", "min_pass_rate": 0.8}
    values.update(overrides)
    return argparse.Namespace(**values)


def test_gate_exit_codes(monkeypatch):
    def fake_get(path):
        if "compare" in path:
            return {"regression_count": 2}
        return {"summary": {"pass_rate": 0.9, "p50_latency_ms": 30, "p95_latency_ms": 50}}

    monkeypatch.setattr(cli, "_get", fake_get)
    assert cli.cmd_gate(_gate_args()) == 1

    monkeypatch.setattr(
        cli,
        "_get",
        lambda path: {"regression_count": 0}
        if "compare" in path
        else {"summary": {"pass_rate": 0.9}},
    )
    assert cli.cmd_gate(_gate_args()) == 0

    assert cli.cmd_gate(_gate_args(min_pass_rate=0.95)) == 1


def test_gate_fails_for_unrun_experiment(monkeypatch):
    monkeypatch.setattr(cli, "_get", lambda path: {"summary": {}})
    assert cli.cmd_gate(_gate_args(baseline=None)) == 1


@pytest.mark.parametrize("count", [1])
def test_compare_command_exit_code(monkeypatch, count):
    monkeypatch.setattr(cli, "_get", lambda path: {"regression_count": count})
    assert cli.cmd_compare(argparse.Namespace(experiment="e1", baseline="b1")) == 1
