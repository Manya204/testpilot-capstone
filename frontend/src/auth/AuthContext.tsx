import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { setUnauthorizedHandler, ApiError } from "../api/client";
import { authApi } from "../api/endpoints";
import type { SessionUser } from "../api/types";
import { clearSession, loadSession, saveSession } from "./sessionStorage";

interface AuthState {
  user: SessionUser | null;
  /** True while a stored session is being re-validated on startup. */
  loading: boolean;
  /** True when the last sign-out was caused by an expired/revoked session. */
  sessionExpired: boolean;
  /** True when the last sign-out could not revoke the session on the server (FSR-05). */
  logoutWarning: boolean;
  isAdmin: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

/** Provides authentication state and actions to the component tree. */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(() => loadSession()?.user ?? null);
  const [loading, setLoading] = useState<boolean>(() => loadSession() !== null);
  const [sessionExpired, setSessionExpired] = useState(false);
  const [logoutWarning, setLogoutWarning] = useState(false);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null);
      setSessionExpired(true);
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  // Re-validate a stored session once so role changes made server-side are picked up.
  useEffect(() => {
    const stored = loadSession();
    if (!stored) return;
    let active = true;
    authApi
      .me()
      .then((me) => {
        // Skip if the session was cleared meanwhile (e.g. a concurrent 401) so it is not resurrected.
        if (!active || !loadSession()) return;
        const refreshed: SessionUser = { id: me.id, username: me.username, role: me.role };
        saveSession({ ...stored, user: refreshed });
        setUser(refreshed);
      })
      .catch(() => {
        // 401 is handled by the API client; other failures keep the stored session.
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (username: string, password: string) => {
    const response = await authApi.login(username, password);
    saveSession({ token: response.access_token, expiresAt: response.expires_at, user: response.user });
    setSessionExpired(false);
    setLogoutWarning(false);
    setUser(response.user);
  }, []);

  const logout = useCallback(async () => {
    let revokeFailed = false;
    try {
      await authApi.logout();
    } catch (error) {
      // Local state is always cleared; a failed revoke (other than an already-invalid 401) is surfaced (FSR-05).
      revokeFailed = !(error instanceof ApiError && error.status === 401);
    }
    clearSession();
    setSessionExpired(false);
    setLogoutWarning(revokeFailed);
    setUser(null);
  }, []);

  const value = useMemo<AuthState>(
    () => ({ user, loading, sessionExpired, logoutWarning, isAdmin: user?.role === "Admin", login, logout }),
    [user, loading, sessionExpired, logoutWarning, login, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/** Access the auth state; must be used inside AuthProvider. */
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
