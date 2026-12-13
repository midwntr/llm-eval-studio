import { useCallback, useEffect, useState } from "react";

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";

interface Summary {
  cases?: number;
  passed?: number;
  pass_rate?: number;
  p50_latency_ms?: number;
  p95_latency_ms?: number;
  input_tokens?: number;
  output_tokens?: number;
  mock_judge_used?: boolean;
}

interface Experiment {
  id: string;
  name: string;
  prompt_name: string;
  prompt_version: string;
  status: string;
  summary: Summary;
}

interface ResultRow {
  case_id: string;
  input: string | null;
  expected: string | null;
  output: string | null;
  passed: boolean;
  latency_ms: number;
}

interface ExperimentDetail extends Experiment {
  results: ResultRow[];
}

interface Comparison {
  regressions: string[];
  regression_count: number;
  improvements: string[];
  baseline: { pass_rate: number | null };
  candidate: { pass_rate: number | null };
}

async function get<T>(path: string): Promise<T> {
  const response = await fetch(`${BASE}${path}`);
  if (!response.ok) throw new Error(`${response.status} ${await response.text()}`);
  return (await response.json()) as T;
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

export default function App() {
  const [experiments, setExperiments] = useState<Experiment[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<ExperimentDetail | null>(null);
  const [baseline, setBaseline] = useState<string>("");
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const rows = await get<Experiment[]>("/experiments");
      setExperiments(rows);
      setSelected((current) => current ?? rows[0]?.id ?? null);
    } catch (err) {
      setError(String(err));
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!selected) return;
    get<ExperimentDetail>(`/experiments/${selected}`)
      .then(setDetail)
      .catch((err) => setError(String(err)));
    setComparison(null);
  }, [selected]);

  const compare = async () => {
    if (!selected || !baseline) return;
    try {
      setComparison(
        await get<Comparison>(`/experiments/${selected}/compare?baseline_id=${baseline}`),
      );
    } catch (err) {
      setError(String(err));
    }
  };

  const summary = detail?.summary ?? {};
  return (
    <div className="layout">
      <aside>
        <h1>LLM Eval Studio</h1>
        <p className="muted">experiments and regressions</p>
        <button className="ghost" onClick={() => void load()}>
          Refresh
        </button>
        <ul>
          {experiments.map((experiment) => (
            <li
              key={experiment.id}
              className={experiment.id === selected ? "active" : ""}
              onClick={() => setSelected(experiment.id)}
            >
              <strong>{experiment.name}</strong>
              <span className="muted small">
                {experiment.prompt_name}@{experiment.prompt_version} · {experiment.status}
              </span>
              <span className="small">
                pass rate {experiment.summary?.pass_rate ?? "n/a"}
              </span>
            </li>
          ))}
          {!experiments.length && <li className="muted">No experiments. Run `make demo`.</li>}
        </ul>
      </aside>

      <main>
        {error && <div className="error">{error}</div>}
        {!detail && <p className="muted">Select an experiment.</p>}
        {detail && (
          <>
            <section className="card">
              <h2>{detail.name}</h2>
              <p className="muted">
                {detail.prompt_name}@{detail.prompt_version} · {detail.status} ·{" "}
                {summary.mock_judge_used ? "mock judge used" : "no mock judge"}
              </p>
              <div className="metrics">
                <Metric label="pass rate" value={summary.pass_rate ?? "n/a"} />
                <Metric label="passed" value={`${summary.passed ?? 0}/${summary.cases ?? 0}`} />
                <Metric label="p50 ms" value={summary.p50_latency_ms ?? "n/a"} />
                <Metric label="p95 ms" value={summary.p95_latency_ms ?? "n/a"} />
                <Metric label="input tokens" value={summary.input_tokens ?? 0} />
                <Metric label="output tokens" value={summary.output_tokens ?? 0} />
              </div>
              <div className="row">
                <a href={`${BASE}/experiments/${detail.id}/export?format=json`} target="_blank">
                  Export JSON
                </a>
                <a href={`${BASE}/experiments/${detail.id}/export?format=csv`} target="_blank">
                  Export CSV
                </a>
              </div>
            </section>

            <section className="card">
              <h3>Compare against baseline</h3>
              <div className="row">
                <select value={baseline} onChange={(event) => setBaseline(event.target.value)}>
                  <option value="">choose baseline…</option>
                  {experiments
                    .filter((experiment) => experiment.id !== detail.id)
                    .map((experiment) => (
                      <option key={experiment.id} value={experiment.id}>
                        {experiment.name} ({experiment.prompt_version})
                      </option>
                    ))}
                </select>
                <button disabled={!baseline} onClick={() => void compare()}>
                  Compare
                </button>
              </div>
              {comparison && (
                <div className="comparison">
                  <p>
                    Baseline pass rate {comparison.baseline.pass_rate ?? "n/a"} → candidate{" "}
                    {comparison.candidate.pass_rate ?? "n/a"}
                  </p>
                  <p className={comparison.regression_count ? "bad" : "good"}>
                    {comparison.regression_count} regressions, {comparison.improvements.length}{" "}
                    improvements
                  </p>
                  <p className="muted small">
                    Regressed case IDs: {comparison.regressions.slice(0, 8).join(", ")}
                    {comparison.regressions.length > 8 ? "…" : ""}
                  </p>
                </div>
              )}
            </section>

            <section className="card">
              <h3>Case results</h3>
              <table>
                <thead>
                  <tr>
                    <th>case</th>
                    <th>expected</th>
                    <th>output</th>
                    <th>latency</th>
                    <th>verdict</th>
                  </tr>
                </thead>
                <tbody>
                  {detail.results.map((result) => (
                    <tr key={result.case_id} className={result.passed ? "" : "failed"}>
                      <td>{result.input}</td>
                      <td>{result.expected}</td>
                      <td className="output">{result.output}</td>
                      <td>{result.latency_ms.toFixed(0)} ms</td>
                      <td>{result.passed ? "pass" : "fail"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
