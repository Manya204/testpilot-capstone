import { clearSession, getToken } from "../auth/sessionStorage";

/** Error detail entry produced by the backend's validation handler. */
export interface ErrorDetail {
  loc: string[];
  message: string;
  type: string;
}

/** Uniform API error: backend body is {"error": {code, message, details}}. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: ErrorDetail[];

  constructor(status: number, code: string, message: string, details: ErrorDetail[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

/** Query parameters; undefined, null and empty-string values are omitted. */
type Query = object;

export interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: unknown;
  query?: Query;
  /** Attach the bearer token (default true). */
  auth?: boolean;
}

let unauthorizedHandler: (() => void) | null = null;

/** Register a callback invoked when an authenticated request gets 401 (session expired/revoked). */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

/** Resolve the API base URL from VITE_API_BASE_URL; there is deliberately no hardcoded fallback. */
export function getApiBaseUrl(): string {
  return validateApiBaseUrl(import.meta.env.VITE_API_BASE_URL, import.meta.env.PROD);
}

const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]", "::1"]);

/**
 * Validate the configured base URL (FSR-04). Production builds must use https unless the host is
 * loopback, so bearer tokens are never sent in clear text over a network. Note: VITE_* values are
 * embedded in the public bundle and must never hold secrets.
 */
export function validateApiBaseUrl(base: string | undefined, isProduction: boolean): string {
  if (!base) {
    throw new ApiError(0, "config_error", "VITE_API_BASE_URL is not configured (see frontend/.env.example).");
  }
  let parsed: URL;
  try {
    parsed = new URL(base);
  } catch {
    throw new ApiError(0, "config_error", "VITE_API_BASE_URL is not a valid absolute URL.");
  }
  if (parsed.username || parsed.password) {
    throw new ApiError(0, "config_error", "VITE_API_BASE_URL must not contain credentials.");
  }
  if (parsed.search || parsed.hash) {
    throw new ApiError(0, "config_error", "VITE_API_BASE_URL must not contain a query string or fragment.");
  }
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new ApiError(0, "config_error", "VITE_API_BASE_URL must use http or https.");
  }
  if (isProduction && parsed.protocol !== "https:" && !LOOPBACK_HOSTS.has(parsed.hostname)) {
    throw new ApiError(0, "config_error", "VITE_API_BASE_URL must use https in production builds (loopback hosts excepted).");
  }
  // Normalised: origin + path without trailing slashes.
  return `${parsed.origin}${parsed.pathname}`.replace(/\/+$/, "");
}

function buildUrl(path: string, query?: Query): string {
  const url = `${getApiBaseUrl()}/api/v1${path}`;
  if (!query) return url;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query as Record<string, unknown>)) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${url}?${qs}` : url;
}

async function toApiError(response: Response): Promise<ApiError> {
  let code = "error";
  let message = `Request failed (${response.status})`;
  let details: ErrorDetail[] = [];
  try {
    const data = (await response.json()) as { error?: { code?: string; message?: string; details?: ErrorDetail[] } };
    if (data.error) {
      code = data.error.code ?? code;
      message = data.error.message ?? message;
      details = Array.isArray(data.error.details) ? data.error.details : [];
    }
  } catch {
    // Non-JSON error body: keep the generic message.
  }
  return new ApiError(response.status, code, message, details);
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const { method = "GET", body, query, auth = true } = options;
  const headers: Record<string, string> = {};
  const token = auth ? getToken() : null;
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let response: Response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(0, "network_error", "Unable to reach the server. Check your connection and try again.");
  }

  if (!response.ok) {
    const apiError = await toApiError(response);
    // Wrong credentials / wrong current password also use 401 but are not session expiry.
    if (response.status === 401 && token && apiError.code !== "invalid_credentials") {
      clearSession();
      unauthorizedHandler?.();
    }
    throw apiError;
  }
  return response;
}

/** JSON request returning the parsed body (undefined for 204). */
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await send(path, options);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** Authenticated download of a CSV export; returns the blob and server-provided filename. */
export async function fetchFile(
  path: string,
  query: Query | undefined,
  fallbackName: string,
): Promise<{ blob: Blob; filename: string }> {
  const response = await send(path, { query });
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  return { blob: await response.blob(), filename: safeFilename(match?.[1], fallbackName) };
}

const SAFE_FILENAME = /^[A-Za-z0-9][A-Za-z0-9._-]{0,95}\.csv$/i;

/** Accept a server-provided filename only if it is a plain name with a .csv extension (FSR-08); otherwise use the fallback. */
export function safeFilename(candidate: string | undefined, fallbackName: string): string {
  return candidate && SAFE_FILENAME.test(candidate) && !candidate.includes("..") ? candidate : fallbackName;
}

/** Delay before releasing the object URL so slower browsers can start the download. */
export const REVOKE_DELAY_MS = 10_000;

/** Trigger a browser download for a blob (token never appears in the URL). */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), REVOKE_DELAY_MS);
}

/** Map a 422 error's details to {field: message} for inline form display. */
export function fieldErrors(error: unknown): Record<string, string> {
  const out: Record<string, string> = {};
  if (error instanceof ApiError) {
    for (const d of error.details) {
      const field = d.loc[d.loc.length - 1];
      if (field && !(field in out)) out[field] = d.message;
    }
  }
  return out;
}

/** Human-readable message for any thrown value, with 401/403 wording. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) return "You do not have permission to perform this action.";
    if (error.status === 401 && error.code !== "invalid_credentials") return "Your session has expired. Please sign in again.";
    return error.message;
  }
  return "Something went wrong. Please try again.";
}
