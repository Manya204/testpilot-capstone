import { dashboardApi } from "../api/endpoints";
import { DEFECT_STATUSES, PRIORITIES, RESULTS } from "../api/types";
import type { DashboardSummary } from "../api/types";
import { EmptyState, ErrorMessage, Loading } from "../components/Feedback";
import { useAsync } from "../lib/hooks";
import { formatPct } from "../lib/format";

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="card metric">
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}

function Breakdown({ title, rows }: { title: string; rows: [string, number][] }) {
  const max = Math.max(1, ...rows.map(([, n]) => n));
  return (
    <section className="card" aria-label={title}>
      <h3>{title}</h3>
      <table>
        <thead>
          <tr>
            <th scope="col">Category</th>
            <th scope="col">Count</th>
            <th scope="col">
              <span className="visually-hidden">Share</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, count]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              <td>{count}</td>
              <td>
                <progress max={max} value={count} aria-label={`${name} share`} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function isEmpty(s: DashboardSummary): boolean {
  return s.totals.requirements + s.totals.test_cases + s.totals.executions + s.totals.open_defects === 0;
}

/** Dashboard and execution metrics (FR-DASH-01..05). */
export function DashboardPage() {
  const { data, error, loading, reload } = useAsync(() => dashboardApi.summary(), []);

  return (
    <section aria-labelledby="dash-title">
      <h1 id="dash-title">Dashboard</h1>
      {loading && <Loading label="Loading dashboard…" />}
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      {data && (
        <>
          {isEmpty(data) && <EmptyState message="No data yet. Create requirements and test cases to see metrics." />}
          <dl className="metrics">
            <Metric label="Requirements" value={data.totals.requirements} />
            <Metric label="Test cases" value={data.totals.test_cases} />
            <Metric label="Executions" value={data.totals.executions} />
            <Metric label="Open defects" value={data.totals.open_defects} />
            <Metric label="Requirement coverage" value={formatPct(data.requirement_coverage_pct)} />
            <Metric label="Pass rate (latest runs)" value={formatPct(data.pass_rate_pct)} />
          </dl>
          <div className="grid">
            <Breakdown
              title="Latest result per test case"
              rows={[...RESULTS.map((r): [string, number] => [r, data.latest_results[r] ?? 0]), ["Not run", data.latest_results.NotRun ?? 0]]}
            />
            <Breakdown title="Defects by severity" rows={PRIORITIES.map((p): [string, number] => [p, data.defects_by_severity[p] ?? 0])} />
            <Breakdown title="Defects by status" rows={DEFECT_STATUSES.map((s): [string, number] => [s, data.defects_by_status[s] ?? 0])} />
          </div>
        </>
      )}
    </section>
  );
}
