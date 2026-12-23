import { FormEvent, useState } from "react";
import { errorMessage, fieldErrors } from "../api/client";
import { usersApi } from "../api/endpoints";
import { ROLES } from "../api/types";
import type { Role, User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { EmptyState, ErrorMessage, Loading, Notice } from "../components/Feedback";
import { SelectField, TextField } from "../components/Fields";
import { PAGE_SIZE, Pagination } from "../components/Pagination";
import { formatDate } from "../lib/format";
import { useAsync } from "../lib/hooks";
import { hasErrors, validateNewPassword, validateNewUser, type Errors } from "../lib/validation";

function CreateUserForm({ onSaved, onCancel }: { onSaved: () => void; onCancel: () => void }) {
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<Role>("Tester");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validateNewUser({ username, email, password });
    setErrors(found);
    setFormError(null);
    if (hasErrors(found)) return;
    setSaving(true);
    try {
      await usersApi.create({ username: username.trim(), email: email.trim(), password, role });
      onSaved();
    } catch (error) {
      setErrors(fieldErrors(error));
      setFormError(errorMessage(error));
      setSaving(false);
    }
  }

  return (
    <form className="card form" onSubmit={onSubmit} noValidate aria-label="New user">
      <h2>New user</h2>
      <TextField label="Username" value={username} onChange={setUsername} error={errors.username} autoComplete="off" required />
      <TextField label="Email" type="email" value={email} onChange={setEmail} error={errors.email} autoComplete="off" required />
      <TextField
        label="Initial password"
        type="password"
        value={password}
        onChange={setPassword}
        error={errors.password}
        hint="At least 12 characters."
        autoComplete="new-password"
        required
      />
      <SelectField label="Role" value={role} options={ROLES} onChange={(v) => v && setRole(v)} />
      {formError && (
        <p role="alert" className="field-error">
          {formError}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Creating…" : "Create user"}
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function ResetPasswordForm({ user, onDone, onCancel }: { user: User; onDone: () => void; onCancel: () => void }) {
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validateNewPassword(password);
    setErrors(found);
    setFormError(null);
    if (hasErrors(found)) return;
    setSaving(true);
    try {
      await usersApi.resetPassword(user.id, password);
      onDone();
    } catch (error) {
      setErrors(fieldErrors(error));
      setFormError(errorMessage(error));
      setSaving(false);
    }
  }

  return (
    <form className="card form" onSubmit={onSubmit} noValidate aria-label={`Reset password for ${user.username}`}>
      <h2>Reset password for {user.username}</h2>
      <TextField label="New password" type="password" value={password} onChange={setPassword} error={errors.new_password} autoComplete="new-password" required />
      {formError && (
        <p role="alert" className="field-error">
          {formError}
        </p>
      )}
      <div className="actions">
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Resetting…" : "Reset password"}
        </button>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

/** Admin-only user management (FR-AUTH / RBAC); Testers see a permission message and no request is made. */
export function UsersPage() {
  const { isAdmin } = useAuth();
  if (!isAdmin) {
    return (
      <section aria-labelledby="users-title">
        <h1 id="users-title">Users</h1>
        <div role="alert" className="state state-error">
          <p>You do not have permission to manage users.</p>
        </div>
      </section>
    );
  }
  return <UsersAdmin />;
}

function UsersAdmin() {
  const { user: me } = useAuth();
  const [offset, setOffset] = useState(0);
  const [creating, setCreating] = useState(false);
  const [resetting, setResetting] = useState<User | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<unknown>(null);
  const { data, error, loading, reload } = useAsync(() => usersApi.list({ limit: PAGE_SIZE, offset }), [offset]);

  async function act(fn: () => Promise<unknown>, success: string) {
    setActionError(null);
    setMessage(null);
    try {
      await fn();
      setMessage(success);
      reload();
    } catch (e) {
      setActionError(e);
    }
  }

  return (
    <section aria-labelledby="users-title">
      <div className="row-between">
        <h1 id="users-title">Users</h1>
        <button type="button" className="btn btn-primary" onClick={() => setCreating(true)}>
          New user
        </button>
      </div>
      {message && <Notice>{message}</Notice>}
      {creating && (
        <CreateUserForm
          onCancel={() => setCreating(false)}
          onSaved={() => {
            setCreating(false);
            setMessage("User created.");
            reload();
          }}
        />
      )}
      {resetting && (
        <ResetPasswordForm
          user={resetting}
          onCancel={() => setResetting(null)}
          onDone={() => {
            setMessage(`Password reset for ${resetting.username}; their sessions were revoked.`);
            setResetting(null);
          }}
        />
      )}
      {actionError !== null && <ErrorMessage error={actionError} />}
      {loading && <Loading label="Loading users…" />}
      {error !== null && <ErrorMessage error={error} onRetry={reload} />}
      {data && data.items.length === 0 && <EmptyState message="No users found." />}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <caption className="visually-hidden">Users</caption>
            <thead>
              <tr>
                <th scope="col">ID</th>
                <th scope="col">Username</th>
                <th scope="col">Email</th>
                <th scope="col">Role</th>
                <th scope="col">Active</th>
                <th scope="col">Created</th>
                <th scope="col">Actions</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((u) => (
                <tr key={u.id}>
                  <td>{u.id}</td>
                  <th scope="row">{u.username}</th>
                  <td>{u.email}</td>
                  <td>
                    <select
                      aria-label={`Role for ${u.username}`}
                      value={u.role}
                      disabled={u.id === me?.id}
                      onChange={(e) => void act(() => usersApi.update(u.id, { role: e.target.value as Role }), `Role updated for ${u.username}.`)}
                    >
                      {ROLES.map((r) => (
                        <option key={r} value={r}>
                          {r}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td>{u.is_active ? "Yes" : "No"}</td>
                  <td>{formatDate(u.created_at)}</td>
                  <td className="actions">
                    <button
                      type="button"
                      className="btn"
                      disabled={u.id === me?.id}
                      onClick={() => void act(() => usersApi.update(u.id, { is_active: !u.is_active }), `${u.username} ${u.is_active ? "deactivated" : "activated"}.`)}
                    >
                      {u.is_active ? "Deactivate" : "Activate"}{" "}
                      <span className="visually-hidden">{u.username}</span>
                    </button>
                    <button type="button" className="btn" onClick={() => void act(() => usersApi.revokeSessions(u.id), `Sessions revoked for ${u.username}.`)}>
                      Revoke sessions <span className="visually-hidden">for {u.username}</span>
                    </button>
                    <button type="button" className="btn" onClick={() => setResetting(u)}>
                      Reset password <span className="visually-hidden">for {u.username}</span>
                    </button>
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
