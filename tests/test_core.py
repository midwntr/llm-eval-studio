from __future__ import annotations

import unittest

from evalstudio.core import EvalStore, compare_experiments, export_experiment, quality_gate
from evalstudio.data import CASES, EVALUATORS, recorded_outputs
from evalstudio.evaluators import evaluate
from evalstudio.redaction import redact


def build():
    store = EvalStore()
    dataset = store.add_dataset("labelled-30", CASES)
    for evaluator in EVALUATORS:
        store.register_evaluator(evaluator["name"], evaluator["kind"], evaluator["config"])
    names = ["contains", "tool_error", "rubric"]
    baseline = store.add_experiment("baseline", dataset.id, "v1", names)
    regressed = store.add_experiment("regressed", dataset.id, "v2", names)
    store.run_experiment(baseline.id, recorded_outputs(False))
    store.run_experiment(regressed.id, recorded_outputs(True))
    return store, baseline, regressed


class RedactionTests(unittest.TestCase):
    def test_recursive_redaction(self):
        value = {
            "authorization": "Bearer abc",
            "nested": {"password": "hunter2", "note": "mail bob@example.com"},
            "items": [{"token": "sk-abcdefghijk12345"}],
            "keep": "visible",
        }
        result = redact(value)
        self.assertEqual(result["authorization"], "[REDACTED]")
        self.assertEqual(result["nested"]["password"], "[REDACTED]")
        self.assertNotIn("bob@example.com", result["nested"]["note"])
        self.assertEqual(result["items"][0]["token"], "[REDACTED]")
        self.assertEqual(result["keep"], "visible")


class DatasetTests(unittest.TestCase):
    def test_thirty_labelled_cases(self):
        self.assertEqual(len(CASES), 30)
        categories = {case["category"] for case in CASES}
        self.assertTrue({"qa", "json", "tool_failure"} <= categories)
        self.assertEqual(len({case["id"] for case in CASES}), 30)


class EvaluationTests(unittest.TestCase):
    def test_unknown_evaluator_kind_fails(self):
        result = evaluate(["nope"], {"nope": {"kind": "nope", "config": {}}}, CASES[0], "x")
        self.assertFalse(result["passed"])

    def test_baseline_passes_and_regression_fails(self):
        _, baseline, regressed = build()
        self.assertEqual(baseline.summary["cases"], 30)
        self.assertGreaterEqual(baseline.summary["pass_rate"], 0.9)
        self.assertLess(regressed.summary["pass_rate"], baseline.summary["pass_rate"])
        comparison = compare_experiments(baseline, regressed)
        self.assertGreater(comparison["regression_count"], 0)

    def test_quality_gate_exit_codes(self):
        _, baseline, regressed = build()
        self.assertEqual(quality_gate(baseline.summary), 0)
        self.assertEqual(quality_gate(regressed.summary), 1)

    def test_latency_and_token_totals(self):
        _, baseline, _ = build()
        self.assertGreater(baseline.summary["p50_latency_ms"], 0)
        self.assertGreater(baseline.summary["p95_latency_ms"], 0)
        self.assertGreater(baseline.summary["input_tokens"], 0)
        self.assertGreater(baseline.summary["output_tokens"], 0)

    def test_exports(self):
        _, baseline, _ = build()
        self.assertIn('"results"', export_experiment(baseline, "json"))
        csv_text = export_experiment(baseline, "csv")
        self.assertTrue(csv_text.splitlines()[0].startswith("case_id,input,expected,output,passed"))
        with self.assertRaises(ValueError):
            export_experiment(baseline, "xml")


class TraceTests(unittest.TestCase):
    def test_trace_with_spans(self):
        store = EvalStore()
        trace = store.record_trace(
            "run",
            prompt="p",
            completion="c",
            spans=[{"name": "llm.call", "output": "hi", "output_tokens": 2}],
            input_tokens=3,
            output_tokens=2,
            latency_ms=15.5,
        )
        self.assertEqual(len(store.traces), 1)
        self.assertEqual(trace.spans[0].name, "llm.call")
        self.assertEqual(trace.spans[0].parent_span_id, None)


if __name__ == "__main__":
    unittest.main()
