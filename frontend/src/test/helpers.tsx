import { render } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "../App";
import { saveSession } from "../auth/sessionStorage";
import type { Role } from "../api/types";

/** Synthetic, test-only token; never a real credential. */
export const TEST_TOKEN = "synthetic-test-token";

export interface FakeRequest {
  url: URL;
  path: string;
  method: string;
  headers: Headers;
  body: unknown;
}

export type FakeHandler = (req: FakeRequest) => Response | Promise<Response> | undefined;

export function json(body: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });
}

export function apiError(status: number, code: string, message: string, details: unknown[] = []): Response {
  return json({ error: { code, message, details } }, status);
}

/**
 * Read a Blob's text in the jsdom test environment, where Blob may lack `.text()`.
 * Tries Blob.text, then jsdom's FileReader, then Response(blob).text. Order matters: Node's
 * Response silently coerces a jsdom Blob to the string "[object Blob]" instead of throwing, so it
 * must only be a last resort (for Node-native Blobs, which FileReader rejects with a TypeError).
 */
export async function readBlobText(blob: Blob): Promise<string> {
  if (typeof blob.text === "function") return blob.text();
  try {
    return await new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = () => reject(reader.error ?? new Error("Unable to read blob"));
      reader.readAsText(blob);
    });
  } catch {
    return new Response(blob).text();
  }
}

export function noContent(): Response {
  return new Response(null, { status: 204 });
}

export function page<T>(items: T[], extra: Partial<{ total: number; limit: number; offset: number }> = {}) {
  return { items, total: items.length, limit: 25, offset: 0, ...extra };
}

/** Stub global fetch for a test. Unhandled requests fail loudly. Tests only; app code never mocks. */
export function stubFetch(handler: FakeHandler) {
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input));
    const raw = init?.body;
    const req: FakeRequest = {
      url,
      path: url.pathname.replace(/^\/api\/v1/, ""),
      method: init?.method ?? "GET",
      headers: new Headers(init?.headers),
      body: typeof raw === "string" ? JSON.parse(raw) : undefined,
    };
    const res = await handler(req);
    if (!res) throw new Error(`Unhandled fake request: ${req.method} ${req.path}${url.search}`);
    return res;
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

export function seedSession(role: Role = "Tester", username = "tester1"): void {
  saveSession({
    token: TEST_TOKEN,
    expiresAt: new Date(Date.now() + 3_600_000).toISOString(),
    user: { id: role === "Admin" ? 1 : 2, username, role },
  });
}

/** Render the app at a hash route, optionally with a seeded session. */
export function renderApp(route = "/") {
  window.location.hash = route;
  return render(<App />);
}

/** Default /auth/me handler matching the seeded session. */
export function meFor(role: Role = "Tester", username = "tester1"): Response {
  return json({
    id: role === "Admin" ? 1 : 2,
    username,
    email: `${username}@example.test`,
    role,
    is_active: true,
    created_at: "2026-01-01T00:00:00Z",
  });
}

/** Stub fetch for a signed-in session: seeds sessionStorage and answers /auth/me automatically. */
export function stubApi(role: Role, handler: FakeHandler) {
  const username = role === "Admin" ? "admin1" : "tester1";
  seedSession(role, username);
  return stubFetch((req) => (req.path === "/auth/me" ? meFor(role, username) : handler(req)));
}

export const emptySummary = {
  totals: { requirements: 0, test_cases: 0, executions: 0, open_defects: 0 },
  requirement_coverage_pct: null,
  pass_rate_pct: null,
  latest_results: { Pass: 0, Fail: 0, Blocked: 0, Skipped: 0, NotRun: 0 },
  defects_by_severity: { Low: 0, Medium: 0, High: 0, Critical: 0 },
  defects_by_status: { Open: 0, "In Progress": 0, Resolved: 0, Closed: 0, Reopened: 0 },
};
