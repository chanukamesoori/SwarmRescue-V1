import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Download, FlaskConical, Play } from "lucide-react";
import { strategyNames, type Config, type Strategy } from "../lib/types";

type Statistic = {
  n: number;
  mean: number | null;
  median: number | null;
  standard_deviation: number | null;
  mean_ci95: number[] | null;
};
interface Summary {
  runs: number;
  successes: number;
  success_rate: number;
  recoveries: number;
  recovery_censored: number;
  tasks_completed_by_peer: number;
  metrics: Record<string, Statistic>;
}
interface Result {
  config: {
    scenario: Config;
    seeds: number[];
    max_steps: number;
    repetitions: number;
    events: unknown[];
    failures: unknown[];
  };
  summary: Record<Strategy, Summary>;
  paired_environment_consistent: Record<string, boolean>;
  runs: {
    policy: Strategy;
    seed: number;
    repetition: number;
    status: string;
    coverage: number;
    completion_ticks: number | null;
    error: string | null;
  }[];
}
interface Job {
  id: string;
  status: string;
  completed: number;
  total: number;
  error: string | null;
}
interface Catalog {
  catalog: { id: string; label: string }[];
  job: Job | null;
}
const metrics = {
  restricted_completion_ticks:
    "Completion ticks · incomplete runs use step limit",
  coverage: "Final search coverage (%)",
  messages: "Logical messages sent",
  communication_bytes: "Communication volume (bytes)",
  duplicate_exploration: "Duplicate drone–cell observations",
  restricted_recovery_delay:
    "Failure resolution ticks · unresolved tasks use remaining limit",
};
async function load<T>(url: string, body?: unknown): Promise<T> {
  const response = await fetch(
    url,
    body === undefined
      ? undefined
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const data = await response.json();
  if (!response.ok)
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check experiment settings and try again.",
    );
  return data as T;
}
const number = (value: number | null | undefined) =>
  value == null
    ? "N/A"
    : value.toLocaleString(undefined, { maximumFractionDigits: 1 });

export function ExperimentDashboard({ config }: { config: Config }) {
  const [form, setForm] = useState({ ...config, size: 12 });
  const [seeds, setSeeds] = useState("42, 43, 44");
  const [steps, setSteps] = useState(200),
    [repetitions, setRepetitions] = useState(1);
  const [environment, setEnvironment] = useState("static");
  const [catalog, setCatalog] = useState<Catalog>({ catalog: [], job: null });
  const [resultId, setResultId] = useState(""),
    [result, setResult] = useState<Result | null>(null);
  const [job, setJob] = useState<Job | null>(null),
    [starting, setStarting] = useState(false);
  const [error, setError] = useState(""),
    [loading, setLoading] = useState(false);
  const [metric, setMetric] = useState<keyof typeof metrics>(
    "restricted_completion_ticks",
  );
  useEffect(() => {
    let disposed = false;
    load<Catalog>("/api/experiments")
      .then((next) => {
        if (disposed) return;
        setCatalog(next);
        setJob(next.job);
        setResultId(
          next.catalog[0]?.id ??
            (next.job?.status === "complete" ? next.job.id : ""),
        );
      })
      .catch((e) => {
        if (!disposed) setError(e.message);
      });
    return () => {
      disposed = true;
    };
  }, []);
  useEffect(() => {
    if (!resultId) return;
    let disposed = false;
    setLoading(true);
    setResult(null);
    load<Result>(`/api/experiments/${resultId}`)
      .then((next) => {
        if (!disposed) {
          setResult(next);
          setError("");
        }
      })
      .catch((e) => {
        if (!disposed) setError(e.message);
      })
      .finally(() => {
        if (!disposed) setLoading(false);
      });
    return () => {
      disposed = true;
    };
  }, [resultId]);
  useEffect(() => {
    if (job?.status !== "running") return;
    let disposed = false;
    const timer = setInterval(() => {
      load<Catalog>("/api/experiments")
        .then((next) => {
          if (disposed) return;
          setCatalog(next);
          setJob(next.job);
          if (next.job?.status === "complete") setResultId(next.job.id);
          if (next.job?.status === "error")
            setError(next.job.error ?? "Experiment failed");
        })
        .catch((e) => {
          if (!disposed) setError(e.message);
        });
    }, 1000);
    return () => {
      disposed = true;
      clearInterval(timer);
    };
  }, [job?.status]);
  const run = async () => {
    setStarting(true);
    setError("");
    const list = seeds
      .split(/[\s,]+/)
      .filter(Boolean)
      .map(Number);
    if (
      !list.length ||
      list.some((v) => !Number.isInteger(v) || v < 0) ||
      list.length > 5 ||
      new Set(list).size !== list.length
    ) {
      setError("Enter one to five distinct nonnegative integer seeds.");
      setStarting(false);
      return;
    }
    try {
      setJob(
        await load<Job>("/api/experiments", {
          scenario: form,
          seeds: list,
          max_steps: steps,
          repetitions,
          environment,
        }),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not start experiment");
    } finally {
      setStarting(false);
    }
  };
  const rows = result
    ? (Object.keys(strategyNames) as Strategy[]).map(
        (key) => [key, result.summary[key]] as const,
      )
    : [];
  const chart = result
    ? rows.map(([policy, summary]) => ({
        name: {
          independent: "Independent",
          centralized: "Centralized",
          fixed: "Fixed",
          adaptive: "Adaptive",
        }[policy],
        mean: summary.metrics[metric]?.mean,
        policy,
      }))
    : [];
  return (
    <section className="research-view" aria-label="Experiment dashboard">
      <div className="research-heading">
        <div>
          <span className="eyebrow">PAIRED SCENARIO EVALUATION</span>
          <h2>Compare coordination strategies</h2>
          <p>
            Actual simulation outcomes across matching maps, seeds, and event
            schedules.
          </p>
        </div>
        <FlaskConical size={26} />
      </div>
      <div className="research-layout">
        <aside className="experiment-setup">
          <h3>New comparison</h3>
          <form
            className="scenario-form"
            onSubmit={(e) => {
              e.preventDefault();
              void run();
            }}
          >
            <label>
              Random seeds
              <input
                aria-label="Experiment seeds"
                required
                value={seeds}
                onChange={(e) => setSeeds(e.target.value)}
              />
            </label>
            <div className="field-pair">
              {(["size", "drone_count", "survivor_count"] as const).map(
                (key) => (
                  <label key={key}>
                    {
                      {
                        size: "Grid size",
                        drone_count: "Agents",
                        survivor_count: "Survivors",
                      }[key]
                    }
                    <input
                      aria-label={`Experiment ${key}`}
                      type="number"
                      required
                      min={key === "size" ? 12 : 0}
                      max={
                        key === "size" ? 50 : key === "drone_count" ? 12 : 50
                      }
                      value={form[key]}
                      onChange={(e) =>
                        setForm({ ...form, [key]: Number(e.target.value) })
                      }
                    />
                  </label>
                ),
              )}
              <label>
                Obstacle density (%)
                <input
                  aria-label="Experiment obstacles"
                  type="number"
                  min={0}
                  max={35}
                  required
                  value={Math.round(form.obstacle_fraction * 100)}
                  onChange={(e) =>
                    setForm({
                      ...form,
                      obstacle_fraction: Number(e.target.value) / 100,
                    })
                  }
                />
              </label>
            </div>
            <label>
              Environment
              <select
                aria-label="Experiment environment"
                value={environment}
                onChange={(e) => setEnvironment(e.target.value)}
              >
                <option value="static">Static environment</option>
                <option value="failure-and-flood">
                  Failure + flood + outage
                </option>
              </select>
            </label>
            <div className="field-pair">
              <label>
                Step limit
                <input
                  aria-label="Experiment step limit"
                  type="number"
                  required
                  min={1}
                  max={1000}
                  value={steps}
                  onChange={(e) => setSteps(Number(e.target.value))}
                />
              </label>
              <label>
                Repeats per seed
                <input
                  aria-label="Experiment repetitions"
                  type="number"
                  required
                  min={1}
                  max={2}
                  value={repetitions}
                  onChange={(e) => setRepetitions(Number(e.target.value))}
                />
              </label>
            </div>
            <button
              className="button primary"
              disabled={starting || job?.status === "running"}
            >
              <Play size={14} />
              Run all four strategies
            </button>
            <p className="form-note">
              Repeats of the same seed check reproducibility. Distinct seeds
              determine statistical sample size.
            </p>
          </form>
          {job && (
            <div className="experiment-job" role="status">
              <strong>
                {job.status === "running"
                  ? "Comparison running"
                  : job.status === "complete"
                    ? "Comparison complete"
                    : "Comparison failed"}
              </strong>
              <p>
                {job.completed} / {job.total} runs
              </p>
              <progress
                aria-label="Experiment progress"
                value={job.completed}
                max={job.total}
              />
            </div>
          )}
        </aside>
        <div className="experiment-results">
          {error && (
            <p className="error-banner" role="alert">
              {error}
            </p>
          )}
          <div className="result-toolbar">
            <label>
              Results
              <select
                aria-label="Comparison results"
                value={resultId}
                onChange={(e) => setResultId(e.target.value)}
              >
                {!resultId && <option value="">Select measured results</option>}
                {catalog.catalog.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.label}
                  </option>
                ))}
                {job?.status === "complete" && (
                  <option value={job.id}>Latest local comparison</option>
                )}
              </select>
            </label>
            {result && (
              <a
                className="button"
                href={`/api/experiments/${resultId}/csv`}
                download
              >
                <Download size={14} />
                Export comparison CSV
              </a>
            )}
          </div>
          {loading ? (
            <div className="research-empty" role="status">
              Loading measured results…
            </div>
          ) : !result ? (
            <div className="research-empty">
              Run a comparison or select a saved pilot to inspect results.
            </div>
          ) : (
            <>
              <div className="result-context">
                <span>
                  {result.config.scenario.size} × {result.config.scenario.size}
                </span>
                <span>{result.config.scenario.drone_count} agents</span>
                <span>{result.config.scenario.survivor_count} survivors</span>
                <span>
                  {Math.round(result.config.scenario.obstacle_fraction * 100)}%
                  obstacles
                </span>
                <span>Seeds {result.config.seeds.join(", ")}</span>
                <span>{result.config.max_steps} step limit</span>
                <span>{result.config.repetitions} repeat(s)</span>
                <span>
                  {result.config.events.length} events ·{" "}
                  {result.config.failures.length} failures
                </span>
              </div>
              {Object.values(result.paired_environment_consistent).some(
                (v) => !v,
              ) && (
                <p className="disconnect-banner">
                  Realized environments differ for some seeds. Inspect event
                  acceptance before interpreting the comparison.
                </p>
              )}
              <div className="comparison-cards">
                {rows.map(([key, row]) => (
                  <article key={key}>
                    <span>{strategyNames[key as Strategy]}</span>
                    <strong>
                      {number(row.success_rate * 100)}
                      <small>% complete</small>
                    </strong>
                    <p>
                      {row.successes} / {row.runs} runs
                    </p>
                  </article>
                ))}
              </div>
              <section className="comparison-chart">
                <label>
                  Compare metric
                  <select
                    aria-label="Comparison metric"
                    value={metric}
                    onChange={(e) =>
                      setMetric(e.target.value as keyof typeof metrics)
                    }
                  >
                    {Object.entries(metrics).map(([key, name]) => (
                      <option key={key} value={key}>
                        {name}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="research-chart">
                  <ResponsiveContainer width="100%" height="100%" minWidth={0}>
                    <BarChart
                      data={chart}
                      margin={{ left: 8, right: 20, top: 20, bottom: 0 }}
                    >
                      <CartesianGrid
                        stroke="#293b48"
                        vertical={false}
                        strokeDasharray="3 5"
                      />
                      <XAxis
                        dataKey="name"
                        interval={0}
                        tick={{ fill: "#a4b6c7", fontSize: 9 }}
                      />
                      <YAxis
                        tick={{ fill: "#8fa3b6", fontSize: 10 }}
                        width={62}
                      />
                      <Tooltip
                        cursor={{ fill: "#263a4644" }}
                        contentStyle={{
                          background: "#17232f",
                          border: "1px solid #3a5263",
                          borderRadius: 8,
                        }}
                        formatter={(v) => [number(Number(v)), "Mean"]}
                      />
                      <Bar
                        dataKey="mean"
                        fill="#52cdb3"
                        radius={[5, 5, 0, 0]}
                        maxBarSize={86}
                        isAnimationActive={false}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <p className="form-note">
                  Seed-level means. N/A values have no applicable observations.
                  Detailed statistics include medians, standard deviations and
                  95% bootstrap intervals.
                </p>
              </section>
              <div className="comparison-table">
                <table>
                  <caption>Measured strategy comparison</caption>
                  <thead>
                    <tr>
                      <th>Strategy</th>
                      <th>Coverage %</th>
                      <th>Completion ticks*</th>
                      <th>Messages</th>
                      <th>Bytes</th>
                      <th>Resolution ticks*</th>
                      <th>Handoffs / peer-completed / unresolved</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map(([key, row]) => (
                      <tr key={key}>
                        <th>{strategyNames[key as Strategy]}</th>
                        {[
                          "coverage",
                          "restricted_completion_ticks",
                          "messages",
                          "communication_bytes",
                          "restricted_recovery_delay",
                        ].map((m) => (
                          <td key={m}>{number(row.metrics[m]?.mean)}</td>
                        ))}
                        <td>
                          {row.recoveries} / {row.tasks_completed_by_peer} /{" "}
                          {row.recovery_censored}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="form-note">
                *Incomplete completion uses the step limit. Unresolved failure
                tasks use the remaining step budget. Every run contributes to
                these metrics.
              </p>
              <details className="research-details">
                <summary>Summary statistics and confidence intervals</summary>
                <div className="comparison-table">
                  <table>
                    <thead>
                      <tr>
                        <th>Strategy</th>
                        <th>Metric</th>
                        <th>Seeds</th>
                        <th>Mean</th>
                        <th>Median</th>
                        <th>SD</th>
                        <th>95% interval</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.flatMap(([key, row]) =>
                        Object.entries(row.metrics).map(([name, s]) => (
                          <tr key={`${key}-${name}`}>
                            <th>{strategyNames[key as Strategy]}</th>
                            <td>{name.replaceAll("_", " ")}</td>
                            <td>{s.n}</td>
                            <td>{number(s.mean)}</td>
                            <td>{number(s.median)}</td>
                            <td>{number(s.standard_deviation)}</td>
                            <td>
                              {s.mean_ci95?.map(number).join(" – ") ?? "N/A"}
                            </td>
                          </tr>
                        )),
                      )}
                    </tbody>
                  </table>
                </div>
              </details>
              <details className="research-details">
                <summary>
                  Individual runs · {result.runs.length} records
                </summary>
                <div className="comparison-table">
                  <table>
                    <thead>
                      <tr>
                        <th>Strategy</th>
                        <th>Seed</th>
                        <th>Repeat</th>
                        <th>Outcome</th>
                        <th>Coverage %</th>
                        <th>Completion tick</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.runs.map((r, i) => (
                        <tr key={i}>
                          <th>{strategyNames[r.policy]}</th>
                          <td>{r.seed}</td>
                          <td>{r.repetition + 1}</td>
                          <td title={r.error ?? undefined}>{r.status}</td>
                          <td>{number(r.coverage)}</td>
                          <td>{number(r.completion_ticks)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </details>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
