import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { loadSession } from "../auth/sessionStorage";
import { TEST_TOKEN, apiError, emptySummary, json, noContent, renderApp, seedSession, stubApi, stubFetch } from "../test/helpers";

const loginBody = (role: "Admin" | "Tester" = "Tester") => ({
  access_token: TEST_TOKEN,
  token_type: "Bearer",
  expires_at: new Date(Date.now() + 3_600_000).toISOString(),
  user: { id: 2, username: "tester1", role },
});

describe("authentication", () => {
  it("shows the login form when signed out", () => {
    renderApp();
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("blocks submission and shows inline errors for empty credentials", async () => {
    const fetchMock = stubFetch(() => undefined);
    renderApp();
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(screen.getByText("Username is required.")).toBeInTheDocument();
    expect(screen.getByText("Password is required.")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("signs in, stores the session and shows the dashboard", async () => {
    stubFetch((req) => {
      if (req.path === "/auth/login") return json(loginBody());
      if (req.path === "/dashboard/summary") return json(emptySummary);
    });
    renderApp();
    await userEvent.type(screen.getByLabelText(/Username/), "tester1");
    await userEvent.type(screen.getByLabelText(/Password/), "synthetic-password");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("heading", { name: "Dashboard" })).toBeInTheDocument();
    expect(loadSession()?.token).toBe(TEST_TOKEN);
    expect(screen.getByText("tester1 (Tester)")).toBeInTheDocument();
  });

  it("sends credentials as JSON without an Authorization header", async () => {
    let posted: unknown;
    let authHeader: string | null = "unset";
    const fetchMock = stubFetch((req) => {
      if (req.path === "/auth/login") {
        posted = req.body;
        authHeader = req.headers.get("Authorization");
        return json(loginBody());
      }
      return json(emptySummary);
    });
    renderApp();
    await userEvent.type(screen.getByLabelText(/Username/), "tester1");
    await userEvent.type(screen.getByLabelText(/Password/), "synthetic-password");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await screen.findByRole("heading", { name: "Dashboard" });
    expect(posted).toEqual({ username: "tester1", password: "synthetic-password" });
    expect(authHeader).toBeNull();
    expect(fetchMock.mock.calls[0][0]).toBe("http://api.test/api/v1/auth/login");
  });

  it("shows the server message for invalid credentials and stays on login", async () => {
    stubFetch(() => apiError(401, "invalid_credentials", "Invalid username or password"));
    renderApp();
    await userEvent.type(screen.getByLabelText(/Username/), "tester1");
    await userEvent.type(screen.getByLabelText(/Password/), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid username or password");
    expect(loadSession()).toBeNull();
  });

  it("returns to login with an expiry notice when the API answers 401", async () => {
    seedSession("Tester");
    stubFetch((req) => {
      if (req.path === "/auth/me") return meResponse();
      return apiError(401, "unauthorized", "Invalid or expired credentials");
    });
    renderApp();
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeInTheDocument();
    expect(screen.getByText(/session has expired/i)).toBeInTheDocument();
    expect(loadSession()).toBeNull();
  });

  it("signs out, revoking the session server-side and clearing storage", async () => {
    const fetchMock = stubApi("Tester", (req) => {
      if (req.path === "/dashboard/summary") return json(emptySummary);
      if (req.path === "/auth/logout") return noContent();
    });
    renderApp();
    await screen.findByRole("heading", { name: "Dashboard" });
    await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await screen.findByRole("heading", { name: "Sign in" });
    expect(loadSession()).toBeNull();
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).endsWith("/auth/logout"))).toBe(true));
  });

  it("warns on the login page when the server cannot revoke the session (FSR-05)", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/dashboard/summary") return json(emptySummary);
      if (req.path === "/auth/logout") return apiError(500, "internal_error", "boom");
    });
    renderApp();
    await screen.findByRole("heading", { name: "Dashboard" });
    await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByText(/could not confirm the session was revoked/i)).toBeInTheDocument();
    expect(loadSession()).toBeNull();
  });

  it("restores a stored session on reload", async () => {
    stubApi("Admin", () => json(emptySummary));
    renderApp();
    expect(await screen.findByText("admin1 (Admin)")).toBeInTheDocument();
  });
});

function meResponse(): Response {
  return json({ id: 2, username: "tester1", email: "t@example.test", role: "Tester", is_active: true, created_at: "2026-01-01T00:00:00Z" });
}
