import { FormEvent, useState } from "react";
import { errorMessage, fieldErrors } from "../api/client";
import { defectsApi } from "../api/endpoints";
import { DEFECT_STATUSES, DEFECT_TRANSITIONS, PRIORITIES } from "../api/types";
import type { Defect, DefectStatus, Priority } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { EmptyState, ErrorMessage, Loading, Notice } from "../components/Feedback";
import { SelectField, TextAreaField, TextField } from "../components/Fields";
import { PAGE_SIZE, Pagination } from "../components/Pagination";
import { formatDate } from "../lib/format";
import { useAsync, useClampOffset } from "../lib/hooks";
import { hasErrors, parseOptionalId, positiveInt, validateDefect, type Errors } from "../lib/validation";

function DefectForm({ initial, onSaved, onCancel }: { initial: Defect | null; onSaved: () => void; onCancel: () => void }) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [severity, setSeverity] = useState<Priority>(initial?.severity ?? "Medium");
  const [executionId, setExecutionId] = useState(initial?.execution_id?.toString() ?? "");
  const [assignedTo, setAssignedTo] = useState(initial?.assigned_to?.toString() ?? "");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validateDefect({ title, description, execution_id: executionId, assigned_to: assignedTo });
    setErrors(found);
    setFormError(null);
    if (hasErrors(found)) return;
    setSaving(true);
    try {
      const body = {
        title: title.trim(),
        description,
        severity,
        execution_id: parseOptionalId(executionId) ?? null,
        assigned_to: parseOptionalId(assignedTo) ?? null,
      };
      if (initial) await defectsApi.update(initial.id, body);
      else await defectsApi.create(body);
      onSaved();
    } catch (error) {
      setErrors(fieldErrors(error));
      setFormError(errorMessage(error));
      setSaving(false);
    }
  }

  return (
    <form className="card form" onSubmit={onSubmit} noValidate aria-label={initial ? "Edit defect" : "New defect"}>
      <h2>{initial ? `Edit ${initial.def_key}` : "New defect"}</h2>
      <TextField label="Title" value={title} onChange={setTitle} error={errors.title} required />
      <TextAreaField label="Description" value={description} onChange={setDescription} error={errors.description} />
      <SelectField label="Severity" value={severity} options={PRIORITIES} onChange={(v) => v && setSeverity(v)} />
      <TextField
        label="Execution ID"
        value={executionId}
        onChange={setExecutionId}
        error={errors.execution_id}
        hint="Optional. Links the defect to a test execution; copy the ID from the Executions page."
      />
      <TextField
        label="Assignee user ID"
        value={assignedTo}
        onChange={setAssignedTo}
        error={errors.assigned_to}
        hint="Optional. Must be an active user. Only Admins can list users, so Testers need the ID from an Admin."
      />
      {formError && (
        <p role="alert" className="field-error">
          {formError}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving…" : "Save defect"}
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function DefectDetail({ id, onClose, onChanged }: { id: number; onClose: () => void; onChanged: () => void }) {
  const { data, error, loading, reload } = useAsync(() => defectsApi.get(id), [id]);
  const [actionError, setActionError] = useState<unknown>(null);

  async function move(status: DefectStatus) {
    setActionError(null);
    try {
      await defectsApi.transition(id, status);
      reload();
      onChanged();
    } catch (e) {
      setActionError(e);
    }
  }

  if (loading && !data) return <Loading label="Loading defect…" />;
  if (error !== null && !data) return <ErrorMessage error={error} onRetry={reload} />;
  if (!data) return null;
  return (
    <section className="card" aria-label={`Details for ${data.def_key}`}>
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      <div className="row-between">
        <h2>
          {data.def_key}: {data.title}
        </h2>
        <button type="button" className="btn" onClick={onClose}>
          Close
        </button>
      </div>
      <p>
        Severity {data.severity} · Status <strong>{data.status}</strong> · updated {formatDate(data.updated_at)}
      </p>
      {data.description && <p className="prewrap">{data.description}</p>}
      {actionError !== null && <ErrorMessage error={actionError} />}
      <div className="actions" role="group" aria-label="Change status">
        {DEFECT_TRANSITIONS[data.status].map((s) => (
          <button key={s} type="button" className="btn" onClick={() => void move(s)}>
            Move to {s}
          </button>
        ))}
      </div>
      <h3>Traceability</h3>
      {data.trace ? (
        <ul>
          <li>
            Execution #{data.trace.execution.id} ({data.trace.execution.result}, {formatDate(data.trace.execution.executed_at)})
          </li>
          <li>
            Test case {data.trace.test_case.tc_key} — {data.trace.test_case.title}
          </li>
          <li>
            Requirements:{" "}
            {data.trace.requirements.length > 0 ? data.trace.requirements.map((r) => `${r.req_key} — ${r.title}`).join("; ") : "none"}
          </li>
        </ul>
      ) : (
        <p>Not linked to an execution.</p>
      )}
    </section>
  );
}

/** Defect management (FR-DEF). */
export function DefectsPage() {
  const { isAdmin } = useAuth();
  const [status, setStatus] = useState<DefectStatus | "">("");
  const [severity, setSeverity] = useState<Priority | "">("");
  const [executionFilter, setExecutionFilter] = useState("");
  const [assigneeFilter, setAssigneeFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const [editing, setEditing] = useState<Defect | "new" | null>(null);
  const [viewing, setViewing] = useState<number | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);

  const executionId = positiveInt(executionFilter);
  const assignedTo = positiveInt(assigneeFilter);

  const { data, error, loading, reload } = useAsync(
    () => defectsApi.list({ status, severity, execution_id: executionId, assigned_to: assignedTo, limit: PAGE_SIZE, offset }),
    [status, severity, executionId, assignedTo, offset],
  );
  useClampOffset(data, offset, setOffset);

  async function remove(d: Defect) {
    if (!window.confirm(`Delete ${d.def_key}? This cannot be undone.`)) return;
    setActionError(null);
    try {
      await defectsApi.remove(d.id);
      setMessage(`${d.def_key} deleted.`);
      reload();
    } catch (e) {
      setActionError(e);
    }
  }

  return (
    <section aria-labelledby="def-title">
      <div className="row-between">
        <h1 id="def-title">Defects</h1>
        <button type="button" className="btn btn-primary" onClick={() => setEditing("new")}>
          New defect
        </button>
      </div>
      {message && <Notice>{message}</Notice>}
      {editing && (
        <DefectForm
          initial={editing === "new" ? null : editing}
          onCancel={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            setMessage("Defect saved.");
            reload();
          }}
        />
      )}
      {viewing !== null && <DefectDetail key={viewing} id={viewing} onClose={() => setViewing(null)} onChanged={reload} />}
      <form className="filters" role="search" aria-label="Filter defects" onSubmit={(e) => e.preventDefault()}>
        <SelectField label="Status" value={status} options={DEFECT_STATUSES} placeholder="All" onChange={(v) => { setStatus(v); setOffset(0); }} />
        <SelectField label="Severity" value={severity} options={PRIORITIES} placeholder="All" onChange={(v) => { setSeverity(v); setOffset(0); }} />
        <TextField label="Filter by execution ID" value={executionFilter} onChange={(v) => { setExecutionFilter(v); setOffset(0); }} hint="Ignored if not a positive whole number." />
        <TextField label="Filter by assignee ID" value={assigneeFilter} onChange={(v) => { setAssigneeFilter(v); setOffset(0); }} hint="Ignored if not a positive whole number." />
      </form>
      {actionError !== null && <ErrorMessage error={actionError} />}
      {loading && <Loading label="Loading defects…" />}
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      {data && data.items.length === 0 && <EmptyState message="No defects found." />}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <caption className="visually-hidden">Defects</caption>
            <thead>
              <tr>
                <th scope="col">Key</th>
                <th scope="col">Title</th>
                <th scope="col">Severity</th>
                <th scope="col">Status</th>
                <th scope="col">Execution</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((d) => (
                <tr key={d.id}>
                  <th scope="row">{d.def_key}</th>
                  <td>{d.title}</td>
                  <td>{d.severity}</td>
                  <td>{d.status}</td>
                  <td>{d.execution_id ?? "—"}</td>
                  <td className="actions">
                    <button type="button" className="btn" aria-label={`View ${d.def_key}`} onClick={() => setViewing(d.id)}>
                      View
                    </button>
                    <button type="button" className="btn" aria-label={`Edit ${d.def_key}`} onClick={() => setEditing(d)}>
                      Edit
                    </button>
                    {isAdmin && (
                      <button type="button" className="btn btn-danger" aria-label={`Delete ${d.def_key}`} onClick={() => void remove(d)}>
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
