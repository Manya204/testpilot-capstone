import { FormEvent, useState } from "react";
import { ApiError, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { TextField } from "../components/Fields";
import { hasErrors, validateLogin, type Errors } from "../lib/validation";

/** Sign-in form. */
export function LoginPage() {
  const { login, sessionExpired, logoutWarning } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validateLogin(username, password);
    setErrors(found);
    setFormError(null);
    if (hasErrors(found)) return;
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      window.location.hash = "/";
    } catch (error) {
      setFormError(error instanceof ApiError && error.status === 422 ? "Check your username and password." : errorMessage(error));
      setSubmitting(false);
    }
  }

  return (
    <main className="login">
      <h1>TestPilot</h1>
      <h2>Sign in</h2>
      {sessionExpired && (
        <p role="status" className="notice">
          Your session has expired. Please sign in again.
        </p>
      )}
      {logoutWarning && (
        <p role="status" className="notice">
          You were signed out on this device, but the server could not confirm the session was revoked. It will expire on its own.
        </p>
      )}
      <form onSubmit={onSubmit} noValidate aria-label="Sign in">
        <TextField label="Username" value={username} onChange={setUsername} error={errors.username} autoComplete="username" required />
        <TextField
          label="Password"
          type="password"
          value={password}
          onChange={setPassword}
          error={errors.password}
          autoComplete="current-password"
          required
        />
        {formError && (
          <p role="alert" className="field-error">
            {formError}
          </p>
        )}
        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Signing in…" : "Sign in"}
        </button>
      </form>
    </main>
  );
}
