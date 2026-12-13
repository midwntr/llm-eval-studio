"""Run baseline and regressed experiments and fail when the gate does not behave."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evalstudio.cli import build_demo  # noqa: E402
from evalstudio.core import compare_experiments, quality_gate  # noqa: E402


def main() -> int:
    _, baseline, regressed = build_demo()
    comparison = compare_experiments(baseline, regressed)
    checks = {
        "baseline pass rate >= 0.9": baseline.summary["pass_rate"] >= 0.9,
        "baseline gate passes": quality_gate(baseline.summary) == 0,
        "regressed gate fails": quality_gate(regressed.summary) == 1,
        "regressions detected": comparison["regression_count"] > 0,
        "regressed pass rate below baseline": regressed.summary["pass_rate"] < baseline.summary["pass_rate"],
    }
    print(f"baseline:  pass_rate={baseline.summary['pass_rate']} p50={baseline.summary['p50_latency_ms']}ms p95={baseline.summary['p95_latency_ms']}ms tokens={baseline.summary['input_tokens']}/{baseline.summary['output_tokens']}")
    print(f"regressed: pass_rate={regressed.summary['pass_rate']} p50={regressed.summary['p50_latency_ms']}ms p95={regressed.summary['p95_latency_ms']}ms tokens={regressed.summary['input_tokens']}/{regressed.summary['output_tokens']}")
    print(f"regressions: {comparison['regression_count']}")
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
