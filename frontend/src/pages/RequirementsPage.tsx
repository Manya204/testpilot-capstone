import { FormEvent, useRef, useState } from "react";
import { errorMessage, fieldErrors } from "../api/client";
import { requirementsApi, testCasesApi } from "../api/endpoints";
import { PRIORITIES, REQUIREMENT_STATUSES } from "../api/types";
import type { Priority, Requirement, RequirementStatus } from "../api/types";
import { EmptyState, ErrorMessage, Loading, Notice, PICKER_LIMIT, PickerLimitNotice } from "../components/Feedback";
import { SelectField, TextAreaField, TextField } from "../components/Fields";
import { PAGE_SIZE, Pagination } from "../components/Pagination";
import { useAuth } from "../auth/AuthContext";
import { formatDate } from "../lib/format";
import { useAsync, useClampOffset, useDebouncedValue } from "../lib/hooks";
import { hasErrors, validateRequirement, type Errors } from "../lib/validation";

function RequirementForm({
  initial,
  onSaved,
  onCancel,
}: {
  initial: Requirement | null;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [priority, setPriority] = useState<Priority>(initial?.priority ?? "Medium");
  const [status, setStatus] = useState<RequirementStatus>(initial?.status ?? "Draft");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validateRequirement({ title, description });
    setErrors(found);
    setFormError(null);
    if (hasErrors(found)) return;
    setSaving(true);
    try {
      const body = { title: title.trim(), description, priority, status };
      if (initial) await requirementsApi.update(initial.id, body);
      else await requirementsApi.create(body);
      onSaved();
    } catch (error) {
      setErrors(fieldErrors(error));
      setFormError(errorMessage(error));
      setSaving(false);
    }
  }

  return (
    <form className="card form" onSubmit={onSubmit} noValidate aria-label={initial ? "Edit requirement" : "New requirement"}>
      <h2>{initial ? `Edit ${initial.req_key}` : "New requirement"}</h2>
      <TextField label="Title" value={title} onChange={setTitle} error={errors.title} required />
      <TextAreaField label="Description" value={description} onChange={setDescription} error={errors.description} />
      <SelectField label="Priority" value={priority} options={PRIORITIES} onChange={(v) => v && setPriority(v)} />
      <SelectField label="Status" value={status} options={REQUIREMENT_STATUSES} onChange={(v) => v && setStatus(v)} />
      {formError && (
        <p role="alert" className="field-error">
          {formError}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving…" : "Save requirement"}
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function RequirementDetail({ id, onClose, onChanged }: { id: number; onClose: () => void; onChanged: () => void }) {
  const { data, error, loading, reload } = useAsync(
    () => Promise.all([requirementsApi.get(id), requirementsApi.traceability(id), testCasesApi.list({ limit: PICKER_LIMIT })]),
    [id],
  );
  const [selected, setSelected] = useState("");
  const [actionError, setActionError] = useState<unknown>(null);
  const panelRef = useRef<HTMLElement>(null);

  async function act(fn: () => Promise<unknown>) {
    setActionError(null);
    try {
      await fn();
      reload();
      onChanged();
      // The clicked Link/Unlink button may disappear; keep keyboard focus inside the panel (QA L-1).
      panelRef.current?.focus();
    } catch (e) {
      setActionError(e);
    }
  }

  if (loading && !data) return <Loading label="Loading requirement…" />;
  if (error !== null && !data) return <ErrorMessage error={error} onRetry={reload} />;
  if (!data) return null;
  const [req, trace, cases] = data;
  const linkedIds = new Set(req.test_cases?.map((t) => t.id));
  const candidates = cases.items.filter((c) => !linkedIds.has(c.id));
  const executed = trace.test_cases.filter((t) => t.latest_execution);
  const passed = executed.filter((t) => t.latest_execution?.result === "Pass").length;

  return (
    <section className="card" aria-label={`Traceability for ${req.req_key}`} ref={panelRef} tabIndex={-1}>
      <div className="row-between">
        <h2>
          {req.req_key}: {req.title}
        </h2>
        <button type="button" className="btn" onClick={onClose}>
          Close
        </button>
      </div>
      <p>
        {req.priority} priority · {req.status} · updated {formatDate(req.updated_at)}
      </p>
      <p>
        Coverage: {trace.test_cases.length} linked test case(s), {executed.length} executed, {passed} latest result Pass.
      </p>
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      {req.description && <p className="prewrap">{req.description}</p>}
      {actionError !== null && <ErrorMessage error={actionError} />}
      <h3>Traceability</h3>
      {trace.test_cases.length === 0 ? (
        <EmptyState message="No test cases linked to this requirement yet." />
      ) : (
        <div className="table-wrap">
          <table>
            <caption className="visually-hidden">Linked test cases and their latest execution</caption>
            <thead>
              <tr>
                <th scope="col">Test case</th>
                <th scope="col">Title</th>
                <th scope="col">Latest result</th>
                <th scope="col">Executed</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {trace.test_cases.map((t) => (
                <tr key={t.id}>
                  <th scope="row">{t.tc_key}</th>
                  <td>{t.title}</td>
                  <td>{t.latest_execution?.result ?? "Not run"}</td>
                  <td>{formatDate(t.latest_execution?.executed_at)}</td>
                  <td>
                    <button
                      type="button"
                      className="btn"
                      aria-label={`Unlink ${t.tc_key}`}
                      onClick={() => void act(() => requirementsApi.unlink(id, t.id))}
                    >
                      Unlink
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <form
        className="inline-form"
        onSubmit={(e) => {
          e.preventDefault();
          if (selected) void act(() => requirementsApi.link(id, Number(selected))).then(() => setSelected(""));
        }}
      >
        <div className="field">
          <label htmlFor="link-tc">Link a test case</label>
          <select id="link-tc" value={selected} onChange={(e) => setSelected(e.target.value)}>
            <option value="">Select a test case…</option>
            {candidates.map((c) => (
              <option key={c.id} value={c.id}>
                {c.tc_key} — {c.title}
              </option>
            ))}
          </select>
        </div>
        <button type="submit" className="btn" disabled={!selected}>
          Link
        </button>
      </form>
      <PickerLimitNotice total={cases.total} what="test cases" />
    </section>
  );
}

/** Requirements list, CRUD and traceability (FR-REQ). */
export function RequirementsPage() {
  const { isAdmin } = useAuth();
  const [q, setQ] = useState("");
  const [status, setStatus] = useState<RequirementStatus | "">("");
  const [priority, setPriority] = useState<Priority | "">("");
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState<Requirement | "new" | null>(null);
  const [viewing, setViewing] = useState<number | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  const debouncedQ = useDebouncedValue(q);

  const { data, error, loading, reload } = useAsync(
    () => requirementsApi.list({ q: debouncedQ, status, priority, limit: PAGE_SIZE, offset }),
    [debouncedQ, status, priority, offset],
  );
  useClampOffset(data, offset, setOffset);

  async function remove(req: Requirement) {
    if (!window.confirm(`Delete ${req.req_key}? This cannot be undone.`)) return;
    setActionError(null);
    try {
      await requirementsApi.remove(req.id);
      setMessage(`${req.req_key} deleted.`);
      reload();
    } catch (e) {
      setActionError(e);
    }
  }

  return (
    <section aria-labelledby="req-title">
      <div className="row-between">
        <h1 id="req-title">Requirements</h1>
        <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>
          New requirement
        </button>
      </div>
      {message && <Notice>{message}</Notice>}
      {editing && (
        <RequirementForm
          initial={editing === "new" ? null : editing}
          onCancel={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            setMessage("Requirement saved.");
            reload();
          }}
        />
      )}
      {viewing !== null && <RequirementDetail key={viewing} id={viewing} onClose={() => setViewing(null)} onChanged={reload} />}
      <form className="filters" role="search" aria-label="Filter requirements" onSubmit={(e) => e.preventDefault()}>
        <TextField
          label="Search"
          value={q}
          onChange={(v) => {
            setQ(v);
            setOffset(0);
          }}
          maxLength={100}
        />
        <SelectField label="Status" value={status} options={REQUIREMENT_STATUSES} placeholder="All" onChange={(v) => { setStatus(v); setOffset(0); }} />
        <SelectField label="Priority" value={priority} options={PRIORITIES} placeholder="All" onChange={(v) => { setPriority(v); setOffset(0); }} />
      </form>
      {actionError !== null && <ErrorMessage error={actionError} />}
      {loading && <Loading label="Loading requirements…" />}
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      {data && data.items.length === 0 && <EmptyState message="No requirements found." />}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <caption className="visually-hidden">Requirements</caption>
            <thead>
              <tr>
                <th scope="col">Key</th>
                <th scope="col">Title</th>
                <th scope="col">Priority</th>
                <th scope="col">Status</th>
                <th scope="col">Linked tests</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((r) => (
                <tr key={r.id}>
                  <th scope="row">{r.req_key}</th>
                  <td>{r.title}</td>
                  <td>{r.priority}</td>
                  <td>{r.status}</td>
                  <td>{r.linked_test_case_count === 0 ? "0 (no coverage)" : r.linked_test_case_count}</td>
                  <td className="actions">
                    <button type="button" className="btn" aria-label={`View ${r.req_key}`} onClick={() => setViewing(r.id)}>
                      View
                    </button>
                    <button type="button" className="btn" aria-label={`Edit ${r.req_key}`} onClick={() => setEditing(r)}>
                      Edit
                    </button>
                    {isAdmin && (
                      <button type="button" className="btn btn-danger" aria-label={`Delete ${r.req_key}`} onClick={() => void remove(r)}>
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
