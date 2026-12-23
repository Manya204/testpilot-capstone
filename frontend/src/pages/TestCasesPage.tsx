import { FormEvent, useState } from "react";
import { errorMessage, fieldErrors } from "../api/client";
import { executionsApi, requirementsApi, testCasesApi } from "../api/endpoints";
import { PRIORITIES, TEST_CASE_STATUSES } from "../api/types";
import type { Priority, TestCase, TestCaseStatus } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { ExecutionForm } from "../components/ExecutionForm";
import { EmptyState, ErrorMessage, Loading, Notice, PICKER_LIMIT, PickerLimitNotice } from "../components/Feedback";
import { SelectField, TextAreaField, TextField } from "../components/Fields";
import { PAGE_SIZE, Pagination } from "../components/Pagination";
import { formatDate } from "../lib/format";
import { useAsync, useClampOffset, useDebouncedValue } from "../lib/hooks";
import { hasErrors, validateTestCase, type Errors } from "../lib/validation";

function TestCaseForm({ initial, onSaved, onCancel }: { initial: TestCase | null; onSaved: () => void; onCancel: () => void }) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [preconditions, setPreconditions] = useState(initial?.preconditions ?? "");
  const [steps, setSteps] = useState(initial?.steps ?? "");
  const [expected, setExpected] = useState(initial?.expected_result ?? "");
  const [priority, setPriority] = useState<Priority>(initial?.priority ?? "Medium");
  const [status, setStatus] = useState<TestCaseStatus>(initial?.status ?? "Draft");
  const [reqIds, setReqIds] = useState<number[]>([]);
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  // Requirement links can be chosen at creation only; afterwards use the Requirements page.
  const reqs = useAsync(async () => (initial ? null : await requirementsApi.list({ limit: PICKER_LIMIT })), []);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validateTestCase({ title, preconditions, steps, expected_result: expected });
    setErrors(found);
    setFormError(null);
    if (hasErrors(found)) return;
    setSaving(true);
    try {
      const body = { title: title.trim(), preconditions, steps, expected_result: expected, priority, status };
      if (initial) await testCasesApi.update(initial.id, body);
      else await testCasesApi.create({ ...body, requirement_ids: reqIds });
      onSaved();
    } catch (error) {
      setErrors(fieldErrors(error));
      setFormError(errorMessage(error));
      setSaving(false);
    }
  }

  return (
    <form className="card form" onSubmit={onSubmit} noValidate aria-label={initial ? "Edit test case" : "New test case"}>
      <h2>{initial ? `Edit ${initial.tc_key}` : "New test case"}</h2>
      <TextField label="Title" value={title} onChange={setTitle} error={errors.title} required />
      <TextAreaField label="Preconditions" value={preconditions} onChange={setPreconditions} error={errors.preconditions} />
      <TextAreaField label="Steps" value={steps} onChange={setSteps} error={errors.steps} rows={4} required />
      <TextAreaField label="Expected result" value={expected} onChange={setExpected} error={errors.expected_result} required />
      <SelectField label="Priority" value={priority} options={PRIORITIES} onChange={(v) => v && setPriority(v)} />
      <SelectField label="Status" value={status} options={TEST_CASE_STATUSES} onChange={(v) => v && setStatus(v)} />
      {!initial && reqs.data && reqs.data.items.length > 0 && (
        <fieldset>
          <legend>Link to requirements</legend>
          {reqs.data.items.map((r) => (
            <label key={r.id} className="check">
              <input
                type="checkbox"
                checked={reqIds.includes(r.id)}
                onChange={(e) => setReqIds(e.target.checked ? [...reqIds, r.id] : reqIds.filter((id) => id !== r.id))}
              />
              {r.req_key} — {r.title}
            </label>
          ))}
        </fieldset>
      )}
      {!initial && reqs.data && <PickerLimitNotice total={reqs.data.total} what="requirements" />}
      {formError && (
        <p role="alert" className="field-error">
          {formError}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving…" : "Save test case"}
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function TestCaseDetail({ id, onClose, onChanged }: { id: number; onClose: () => void; onChanged: () => void }) {
  const { data, error, loading, reload } = useAsync(
    () => Promise.all([testCasesApi.get(id), executionsApi.list({ test_case_id: id, limit: 10 })]),
    [id],
  );
  if (loading && !data) return <Loading label="Loading test case…" />;
  if (error !== null && !data) return <ErrorMessage error={error} onRetry={reload} />;
  if (!data) return null;
  const [tc, history] = data;
  return (
    <section className="card" aria-label={`Details for ${tc.tc_key}`}>
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      <div className="row-between">
        <h2>
          {tc.tc_key}: {tc.title}
        </h2>
        <button type="button" className="btn" onClick={onClose}>
          Close
        </button>
      </div>
      <p>
        {tc.priority} priority · {tc.status} · latest result: {tc.latest_execution?.result ?? "Not run"}
      </p>
      {tc.preconditions && (
        <>
          <h3>Preconditions</h3>
          <p className="prewrap">{tc.preconditions}</p>
        </>
      )}
      <h3>Steps</h3>
      <p className="prewrap">{tc.steps}</p>
      <h3>Expected result</h3>
      <p className="prewrap">{tc.expected_result}</p>
      <h3>Requirements</h3>
      {tc.requirements && tc.requirements.length > 0 ? (
        <ul>
          {tc.requirements.map((r) => (
            <li key={r.id}>
              {r.req_key} — {r.title}
            </li>
          ))}
        </ul>
      ) : (
        <p>
          <strong>Untraced:</strong> not linked to any requirement. Link it from the Requirements page.
        </p>
      )}
      <h3>Recent executions</h3>
      {history.items.length === 0 ? (
        <EmptyState message="This test case has not been executed." />
      ) : (
        <ul>
          {history.items.map((e) => (
            <li key={e.id}>
              #{e.id} {e.result} — {formatDate(e.executed_at)}
              {e.environment ? ` (${e.environment})` : ""}
            </li>
          ))}
        </ul>
      )}
      {tc.status === "Deprecated" ? (
        <p>Deprecated test cases cannot be executed.</p>
      ) : (
        <ExecutionForm
          key={tc.id}
          testCaseId={tc.id}
          onSaved={() => {
            reload();
            onChanged();
          }}
        />
      )}
    </section>
  );
}

/** Test case management and execution recording (FR-TC, FR-EXE). */
export function TestCasesPage() {
  const { isAdmin } = useAuth();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<TestCaseStatus | "">("");
  const [priority, setPriority] = useState<Priority | "">("");
  const [requirementId, setRequirementId] = useState("");
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState<TestCase | "new" | null>(null);
  const [viewing, setViewing] = useState<number | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const debouncedQ = useDebouncedValue(q);
  const reqOptions = useAsync(() => requirementsApi.list({ limit: PICKER_LIMIT }), []);

  const { data, error, loading, reload } = useAsync(
    () =>
      testCasesApi.list({
        q: debouncedQ,
        status,
        priority,
        requirement_id: requirementId ? Number(requirementId) : "",
        limit: PAGE_SIZE,
        offset,
      }),
    [debouncedQ, status, priority, requirementId, offset],
  );
  useClampOffset(data, offset, setOffset);

  async function remove(tc: TestCase) {
    if (!window.confirm(`Delete ${tc.tc_key}? This cannot be undone.`)) return;
    setActionError(null);
    try {
      await testCasesApi.remove(tc.id);
      setMessage(`${tc.tc_key} deleted.`);
      reload();
    } catch (e) {
      setActionError(e);
    }
  }

  return (
    <section aria-labelledby="tc-title">
      <div className="row-between">
        <h1 id="tc-title">Test Cases</h1>
        <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>
          New test case
        </button>
      </div>
      {message && <Notice>{message}</Notice>}
      {editing && (
        <TestCaseForm
          initial={editing === "new" ? null : editing}
          onCancel={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            setMessage("Test case saved.");
            reload();
          }}
        />
      )}
      {viewing !== null && <TestCaseDetail key={viewing} id={viewing} onClose={() => setViewing(null)} onChanged={reload} />}
      <form className="filters" role="search" aria-label="Filter test cases" onSubmit={(e) => e.preventDefault()}>
        <TextField label="Search" value={q} onChange={(v) => { setQ(v); setOffset(0); }} maxLength={100} />
        <SelectField label="Status" value={status} options={TEST_CASE_STATUSES} placeholder="All" onChange={(v) => { setStatus(v); setOffset(0); }} />
        <SelectField label="Priority" value={priority} options={PRIORITIES} placeholder="All" onChange={(v) => { setPriority(v); setOffset(0); }} />
        <div className="field">
          <label htmlFor="tc-filter-req">Requirement</label>
          <select id="tc-filter-req" value={requirementId} onChange={(e) => { setRequirementId(e.target.value); setOffset(0); }}>
            <option value="">All</option>
            {reqOptions.data?.items.map((r) => (
              <option key={r.id} value={r.id}>
                {r.req_key} — {r.title}
              </option>
            ))}
          </select>
        </div>
      </form>
      {reqOptions.data && <PickerLimitNotice total={reqOptions.data.total} what="requirements" />}
      {actionError !== null && <ErrorMessage error={actionError} />}
      {loading && <Loading label="Loading test cases…" />}
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      {data && data.items.length === 0 && <EmptyState message="No test cases found." />}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <caption className="visually-hidden">Test cases</caption>
            <thead>
              <tr>
                <th scope="col">Key</th>
                <th scope="col">Title</th>
                <th scope="col">Priority</th>
                <th scope="col">Status</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((t) => (
                <tr key={t.id}>
                  <th scope="row">{t.tc_key}</th>
                  <td>{t.title}</td>
                  <td>{t.priority}</td>
                  <td>{t.status}</td>
                  <td className="actions">
                    <button type="button" className="btn" aria-label={`View ${t.tc_key}`} onClick={() => setViewing(t.id)}>
                      View / run
                    </button>
                    <button type="button" className="btn" aria-label={`Edit ${t.tc_key}`} onClick={() => setEditing(t)}>
                      Edit
                    </button>
                    {isAdmin && (
                      <button type="button" className="btn btn-danger" aria-label={`Delete ${t.tc_key}`} onClick={() => void remove(t)}>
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
