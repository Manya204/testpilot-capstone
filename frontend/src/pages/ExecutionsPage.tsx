import { useState } from "react";
import { executionsApi, testCasesApi } from "../api/endpoints";
import { RESULTS } from "../api/types";
import type { Execution, Result } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ExecutionForm } from "../components/ExecutionForm";
import { EmptyState, ErrorMessage, Loading, Notice, PICKER_LIMIT, PickerLimitNotice } from "../components/Feedback";
import { SelectField, TextField } from "../components/Fields";
import { PAGE_SIZE, Pagination } from "../components/Pagination";
import { formatDate } from "../lib/format";
import { useAsync, useClampOffset } from "../lib/hooks";
import { positiveInt } from "../lib/validation";

function ExecutionDetail({ id, onClose }: { id: number; onClose: () => void }) {
  const { data, error, loading, reload } = useAsync(() => executionsApi.get(id), [id]);
  if (loading && !data) return <Loading label="Loading execution…" />;
  if (error !== null && !data) return <ErrorMessage error={error} onRetry={reload} />;
  if (!data) return null;
  return (
    <section className="card" aria-label={`Execution ${data.id}`}>
      <div className="row-between">
        <h2>Execution #{data.id}</h2>
        <button type="button" className="btn" onClick={onClose}>
          Close
        </button>
      </div>
      <p>
        {data.result} · test case ID {data.test_case_id} · executed {formatDate(data.executed_at)} by user {data.executed_by}
      </p>
      <p>
        Environment: {data.environment || "—"} · Build: {data.build_version || "—"}
      </p>
      {data.notes && <p className="prewrap">{data.notes}</p>}
      <h3>Defects raised</h3>
      {data.defects && data.defects.length > 0 ? (
        <ul>
          {data.defects.map((d) => (
            <li key={d.id}>
              {d.def_key} — {d.title} ({d.status})
            </li>
          ))}
        </ul>
      ) : (
        <p>No defects linked to this execution.</p>
      )}
    </section>
  );
}

function RecordPanel({ onSaved }: { onSaved: () => void }) {
  const [tcId, setTcId] = useState("");
  const cases = useAsync(() => testCasesApi.list({ limit: PICKER_LIMIT }), []);
  const runnable = cases.data?.items.filter((t) => t.status !== "Deprecated") ?? [];
  return (
    <section className="card" aria-label="Record a test execution">
      <h2>Execute a test case</h2>
      {cases.loading && <Loading label="Loading test cases…" />}
      {cases.error !== null && <ErrorMessage error={cases.error} onRetry={cases.reload} />}
      {cases.data && runnable.length === 0 && <EmptyState message="No executable test cases. Create a Draft or Ready test case first." />}
      {runnable.length > 0 && (
        <>
          <div className="field">
            <label htmlFor="exec-tc">Test case</label>
            <select id="exec-tc" value={tcId} onChange={(e) => setTcId(e.target.value)}>
              <option value="">Select a test case…</option>
              {runnable.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.tc_key} — {t.title}
                </option>
              ))}
            </select>
          </div>
          {tcId && <ExecutionForm key={tcId} testCaseId={Number(tcId)} onSaved={onSaved} />}
        </>
      )}
      {cases.data && <PickerLimitNotice total={cases.data.total} what="test cases" />}
    </section>
  );
}

/** Execution history and recording (FR-EXE). */
export function ExecutionsPage() {
  const { isAdmin } = useAuth();
  const [result, setResult] = useState<Result | "">("");
  const [testCaseId, setTestCaseId] = useState("");
  const [executedBy, setExecutedBy] = useState("");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [offset, setOffset] = useState(0);
  const [viewing, setViewing] = useState<number | null>(null);
  const [recording, setRecording] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  const tcFilter = positiveInt(testCaseId);
  const userFilter = positiveInt(executedBy);

  const { data, error, loading, reload } = useAsync(
    () =>
      executionsApi.list({
        result,
        test_case_id: tcFilter,
        executed_by: userFilter,
        from: from ? `${from}T00:00:00Z` : undefined,
        to: to ? `${to}T23:59:59Z` : undefined,
        limit: PAGE_SIZE,
        offset,
      }),
    [result, tcFilter, userFilter, from, to, offset],
  );
  useClampOffset(data, offset, setOffset);

  async function remove(e: Execution) {
    if (!window.confirm(`Delete execution #${e.id}? This cannot be undone.`)) return;
    setActionError(null);
    try {
      await executionsApi.remove(e.id);
      setMessage(`Execution #${e.id} deleted.`);
      reload();
    } catch (err) {
      setActionError(err);
    }
  }

  return (
    <section aria-labelledby="exec-title">
      <div className="row-between">
        <h1 id="exec-title">Executions</h1>
        <button type="button" className="btn btn-primary" onClick={() => setRecording((r) => !r)} aria-expanded={recording}>
          Record execution
        </button>
      </div>
      {message && <Notice>{message}</Notice>}
      {recording && (
        <RecordPanel
          onSaved={() => {
            setMessage("Execution recorded.");
            reload();
          }}
        />
      )}
      {viewing !== null && <ExecutionDetail key={viewing} id={viewing} onClose={() => setViewing(null)} />}
      <form className="filters" role="search" aria-label="Filter executions" onSubmit={(e) => e.preventDefault()}>
        <SelectField label="Result" value={result} options={RESULTS} placeholder="All" onChange={(v) => { setResult(v); setOffset(0); }} />
        <TextField label="Filter by test case ID" value={testCaseId} onChange={(v) => { setTestCaseId(v); setOffset(0); }} hint="Ignored if not a positive whole number." />
        <TextField label="Filter by executor ID" value={executedBy} onChange={(v) => { setExecutedBy(v); setOffset(0); }} hint="User ID from the Executed by column; ignored if not a positive whole number." />
        <TextField label="From" type="date" value={from} onChange={(v) => { setFrom(v); setOffset(0); }} />
        <TextField label="To" type="date" value={to} onChange={(v) => { setTo(v); setOffset(0); }} />
      </form>
      {actionError !== null && <ErrorMessage error={actionError} />}
      {loading && <Loading label="Loading executions…" />}
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      {data && data.items.length === 0 && <EmptyState message="No executions found." />}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <caption className="visually-hidden">Executions, newest first</caption>
            <thead>
              <tr>
                <th scope="col">ID</th>
                <th scope="col">Test case ID</th>
                <th scope="col">Result</th>
                <th scope="col">Environment</th>
                <th scope="col">Build</th>
                <th scope="col">Executed</th>
                <th scope="col">Executed by</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((e) => (
                <tr key={e.id}>
                  <th scope="row">{e.id}</th>
                  <td>{e.test_case_id}</td>
                  <td>{e.result}</td>
                  <td>{e.environment || "—"}</td>
                  <td>{e.build_version || "—"}</td>
                  <td>{formatDate(e.executed_at)}</td>
                  <td>{e.executed_by}</td>
                  <td className="actions">
                    <button type="button" className="btn" aria-label={`View execution ${e.id}`} onClick={() => setViewing(e.id)}>
                      View
                    </button>
                    {isAdmin && (
                      <button type="button" className="btn btn-danger" aria-label={`Delete execution ${e.id}`} onClick={() => void remove(e)}>
                        Delete
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && <Pagination total={data.total} limit={data.limit} offset={data.offset} onChange={setOffset} />}
    </section>
  );
}
