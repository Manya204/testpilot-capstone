import {
  ApiError,
  REVOKE_DELAY_MS,
  errorMessage,
  fetchFile,
  fieldErrors,
  request,
  safeFilename,
  saveBlob,
  setUnauthorizedHandler,
  validateApiBaseUrl,
} from "./client";
import { loadSession, saveSession } from "../auth/sessionStorage";
import { TEST_TOKEN, apiError, json, noContent, readBlobText, seedSession, stubFetch } from "../test/helpers";

/** Await a promise that must reject, returning the rejection value as `unknown`. */
async function rejection(promise: Promise<unknown>): Promise<unknown> {
  try {
    await promise;
  } catch (error) {
    return error;
  }
  throw new Error("Expected the promise to reject");
}

/** Narrowing assertion: fails the test unless the value is an ApiError. */
function assertApiError(value: unknown): asserts value is ApiError {
  expect(value).toBeInstanceOf(ApiError);
}

describe("api client", () => {
  afterEach(() => setUnauthorizedHandler(null));

  it("attaches the bearer token and builds the versioned URL with non-empty query params only", async () => {
    seedSession();
    const fetchMock = stubFetch(() => json({ ok: true }));
    await request("/requirements", { query: { q: "login", status: "", limit: 25, offset: undefined } });
    const [url, init] = fetchMock.mock.calls[0];
    expect(String(url)).toBe("http://api.test/api/v1/requirements?q=login&limit=25");
    expect(new Headers((init as RequestInit).headers).get("Authorization")).toBe(`Bearer ${TEST_TOKEN}`);
  });

  it("does not send Authorization when auth is disabled and returns undefined for 204", async () => {
    seedSession();
    const fetchMock = stubFetch(() => noContent());
    const result = await request("/auth/login", { method: "POST", auth: false });
    expect(result).toBeUndefined();
    expect(new Headers((fetchMock.mock.calls[0][1] as RequestInit).headers).get("Authorization")).toBeNull();
  });

  it("parses the uniform error body into ApiError", async () => {
    stubFetch(() => apiError(422, "validation_error", "Request validation failed", [{ loc: ["body", "title"], message: "too short", type: "x" }]));
    const error = await rejection(request("/requirements", { method: "POST", body: {} }));
    assertApiError(error);
    expect(error.status).toBe(422);
    expect(error.code).toBe("validation_error");
    expect(fieldErrors(error)).toEqual({ title: "too short" });
  });

  it("clears the session and notifies on 401 for an authenticated request", async () => {
    seedSession();
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    stubFetch(() => apiError(401, "unauthorized", "Invalid or expired credentials"));
    await expect(request("/dashboard/summary")).rejects.toMatchObject({ status: 401 });
    expect(handler).toHaveBeenCalledTimes(1);
    expect(loadSession()).toBeNull();
  });

  it("does not treat invalid_credentials 401 as session expiry", async () => {
    seedSession();
    const handler = vi.fn();
    setUnauthorizedHandler(handler);
    stubFetch(() => apiError(401, "invalid_credentials", "Current password is incorrect"));
    await expect(request("/auth/change-password", { method: "POST", body: {} })).rejects.toMatchObject({ code: "invalid_credentials" });
    expect(handler).not.toHaveBeenCalled();
    expect(loadSession()).not.toBeNull();
  });

  it("maps 403 to a permission message without ending the session", async () => {
    seedSession();
    stubFetch(() => apiError(403, "forbidden", "Insufficient permissions"));
    const error = await rejection(request("/users"));
    expect(errorMessage(error)).toMatch(/do not have permission/i);
    expect(loadSession()).not.toBeNull();
  });

  it("reports network failures as ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const error = await rejection(request("/dashboard/summary"));
    assertApiError(error);
    expect(error.status).toBe(0);
    expect(error.code).toBe("network_error");
  });

  it("falls back to a generic message for non-JSON error bodies", async () => {
    stubFetch(() => new Response("<html>oops</html>", { status: 500 }));
    const error = await rejection(request("/dashboard/summary"));
    assertApiError(error);
    expect(error.message).toBe("Request failed (500)");
  });

  it("fails clearly when VITE_API_BASE_URL is not configured", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    const error = await rejection(request("/dashboard/summary"));
    assertApiError(error);
    expect(error.code).toBe("config_error");
  });

  it("uses the server-provided filename for downloads", async () => {
    seedSession();
    stubFetch(() => new Response("a,b\r\n", { status: 200, headers: { "Content-Disposition": 'attachment; filename="requirements.csv"' } }));
    const { filename, blob } = await fetchFile("/exports/requirements.csv", undefined, "fallback.csv");
    expect(filename).toBe("requirements.csv");
    expect(await readBlobText(blob)).toBe("a,b\r\n");
  });

  it("ignores unsafe server-provided filenames (FSR-08)", async () => {
    seedSession();
    stubFetch(() => new Response("a\r\n", { status: 200, headers: { "Content-Disposition": 'attachment; filename="..\\evil.csv"' } }));
    const { filename } = await fetchFile("/exports/requirements.csv", undefined, "requirements.csv");
    expect(filename).toBe("requirements.csv");
  });
});

describe("safeFilename", () => {
  it.each(["requirements.csv", "test-cases_1.csv"])("accepts %s", (name) => {
    expect(safeFilename(name, "fb.csv")).toBe(name);
  });

  it.each(["", "../x.csv", "a/b.csv", "a\\b.csv", ".hidden.csv", "a b.csv", "x..csv", "a".repeat(101) + ".csv"])("rejects %j", (name) => {
    expect(safeFilename(name, "fb.csv")).toBe("fb.csv");
  });

  it.each(["report.txt", "report", "report.csv.exe", "report.exe", "report.html", "csv"])("rejects non-.csv name %j", (name) => {
    expect(safeFilename(name, "fb.csv")).toBe("fb.csv");
  });

  it("uses the fallback when there is no filename", () => {
    expect(safeFilename(undefined, "fb.csv")).toBe("fb.csv");
  });
});

describe("validateApiBaseUrl (FSR-04)", () => {
  it("accepts https in production and trims trailing slashes", () => {
    expect(validateApiBaseUrl("https://api.example.test/", true)).toBe("https://api.example.test");
  });

  it("accepts loopback http in production", () => {
    expect(validateApiBaseUrl("http://127.0.0.1:8000", true)).toBe("http://127.0.0.1:8000");
    expect(validateApiBaseUrl("http://localhost:8000", true)).toBe("http://localhost:8000");
  });

  it("rejects non-loopback http in production", () => {
    expect(() => validateApiBaseUrl("http://api.example.test", true)).toThrowError(/https/);
  });

  it("allows non-loopback http outside production", () => {
    expect(validateApiBaseUrl("http://api.example.test", false)).toBe("http://api.example.test");
  });

  it("rejects missing and malformed values", () => {
    expect(() => validateApiBaseUrl(undefined, false)).toThrowError(/not configured/);
    expect(() => validateApiBaseUrl("not a url", false)).toThrowError(/valid absolute URL/);
  });

  it("rejects credentials, query strings and fragments", () => {
    expect(() => validateApiBaseUrl("https://user:pw@api.example.test", true)).toThrowError(/credentials/);
    expect(() => validateApiBaseUrl("https://user@api.example.test", false)).toThrowError(/credentials/);
    expect(() => validateApiBaseUrl("https://api.example.test?x=1", true)).toThrowError(/query string or fragment/);
    expect(() => validateApiBaseUrl("https://api.example.test/#frag", true)).toThrowError(/query string or fragment/);
  });

  it("rejects non-http(s) schemes", () => {
    expect(() => validateApiBaseUrl("ftp://api.example.test", false)).toThrowError(/http or https/);
  });

  it("returns a normalised origin + path", () => {
    expect(validateApiBaseUrl("HTTPS://API.Example.test:443/base//", true)).toBe("https://api.example.test/base");
    expect(validateApiBaseUrl("http://localhost:8000///", false)).toBe("http://localhost:8000");
  });
});

describe("saveBlob", () => {
  const originalCreate = URL.createObjectURL;
  const originalRevoke = URL.revokeObjectURL;

  afterEach(() => {
    vi.useRealTimers();
    URL.createObjectURL = originalCreate;
    URL.revokeObjectURL = originalRevoke;
  });

  it("revokes the object URL only after a delay", () => {
    vi.useFakeTimers();
    const revoke = vi.fn();
    URL.createObjectURL = vi.fn(() => "blob:test");
    URL.revokeObjectURL = revoke;
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    saveBlob(new Blob(["x"]), "x.csv");
    expect(revoke).not.toHaveBeenCalled();
    vi.advanceTimersByTime(REVOKE_DELAY_MS);
    expect(revoke).toHaveBeenCalledWith("blob:test");
  });
});

describe("session storage", () => {
  it("drops expired sessions", () => {
    saveSession({ token: TEST_TOKEN, expiresAt: "2000-01-01T00:00:00Z", user: { id: 1, username: "u", role: "Tester" } });
    expect(loadSession()).toBeNull();
  });

  it("drops malformed sessions", () => {
    window.sessionStorage.setItem("testpilot.session", "{not json");
    expect(loadSession()).toBeNull();
  });
});
