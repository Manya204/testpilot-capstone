import { FormEvent, useState } from "react";
import { errorMessage, fieldErrors } from "../api/client";
import { authApi } from "../api/endpoints";
import { useAuth } from "../auth/AuthContext";
import { Notice } from "../components/Feedback";
import { TextField } from "../components/Fields";
import { hasErrors, validateChangePassword, type Errors } from "../lib/validation";

/** Own profile and password change. */
export function AccountPage() {
  const { user } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const [saving, setSaving] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validateChangePassword(current, next, confirm);
    setErrors(found);
    setFormError(null);
    setDone(false);
    if (hasErrors(found)) return;
    setSaving(true);
    try {
      await authApi.changePassword(current, next);
      setCurrent("");
      setNext("");
      setConfirm("");
      setDone(true);
    } catch (error) {
      setErrors(fieldErrors(error));
      setFormError(errorMessage(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section aria-labelledby="acct-title">
      <h1 id="acct-title">Account</h1>
      <p>
        Signed in as <strong>{user?.username}</strong> with role {user?.role}.
      </p>
      <form className="card form" onSubmit={onSubmit} noValidate aria-label="Change password">
        <h2>Change password</h2>
        {done && <Notice>Password changed. Your other sessions were signed out.</Notice>}
        <TextField label="Current password" type="password" value={current} onChange={setCurrent} error={errors.current_password} autoComplete="current-password" required />
        <TextField label="New password" type="password" value={next} onChange={setNext} error={errors.new_password} hint="At least 12 characters." autoComplete="new-password" required />
        <TextField label="Confirm new password" type="password" value={confirm} onChange={setConfirm} error={errors.confirm} autoComplete="new-password" required />
        {formError && (
          <p role="alert" className="field-error">
            {formError}
          </p>
        )}
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving…" : "Change password"}
        </button>
      </form>
    </section>
  );
}
