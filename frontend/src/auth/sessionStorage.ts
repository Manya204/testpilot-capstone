import type { SessionUser } from "../api/types";

/**
 * Token storage decision: sessionStorage.
 *
 * - The backend issues an opaque bearer token (not a cookie) with a server-side expiry and revocation, so the
 *   SPA must hold it; cookies/CSRF are not part of the backend design.
 * - sessionStorage is scoped to one tab and cleared when it closes (shorter exposure than localStorage) while
 *   surviving page reloads, which a memory-only token would not.
 * - Trade-off: readable by injected script (XSS). Mitigations: React escaping, no dangerouslySetInnerHTML,
 *   server-side revocation on logout/role change, and a CSP recommended at deployment time.
 */
const KEY = "testpilot.session";

export interface StoredSession {
  token: string;
  expiresAt: string;
  user: SessionUser;
}

/** Persist the session for the current tab. */
export function saveSession(session: StoredSession): void {
  window.sessionStorage.setItem(KEY, JSON.stringify(session));
}

/** Read the stored session, dropping malformed or expired entries. */
export function loadSession(): StoredSession | null {
  const raw = window.sessionStorage.getItem(KEY);
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<StoredSession>;
    if (!parsed.token || !parsed.user || !parsed.expiresAt) throw new Error("malformed");
    if (Date.parse(parsed.expiresAt) <= Date.now()) throw new Error("expired");
    return parsed as StoredSession;
  } catch {
    clearSession();
    return null;
  }
}

/** Current bearer token or null. */
export function getToken(): string | null {
  return loadSession()?.token ?? null;
}

/** Remove the stored session. */
export function clearSession(): void {
  window.sessionStorage.removeItem(KEY);
}
