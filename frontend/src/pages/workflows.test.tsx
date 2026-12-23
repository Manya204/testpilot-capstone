import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { apiError, json, noContent, page, renderApp, stubApi, TEST_TOKEN } from "../test/helpers";
import { REVOKE_DELAY_MS } from "../api/client";

const testCase = {
  id: 4, tc_key: "TC-004", title: "Login rejects bad password", preconditions: "", steps: "1. Open login", expected_result: "Error shown",
  priority: "High", status: "Ready", created_by: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
};

describe("Test cases and execution [FR-TC-01, FR-EXE-01, FR-EXE-03]", () => {
  it("lists test cases and shows an empty state", async () => {
    stubApi("Tester", () => json(page([])));
    renderApp("/test-cases");
    expect(await screen.findByText("No test cases found.")).toBeInTheDocument();
  });

  it("validates required steps and expected result", async () => {
    const fetchMock = stubApi("Tester", () => json(page([])));
    renderApp("/test-cases");
    await screen.findByText("No test cases found.");
    await userEvent.click(screen.getByRole("button", { name: "New test case" }));
    await userEvent.type(screen.getByLabelText(/Title/), "Only a title");
    await userEvent.click(screen.getByRole("button", { name: "Save test case" }));
    expect(screen.getByText("Steps is required.")).toBeInTheDocument();
    expect(screen.getByText("Expected result is required.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toBe(false);
  });

  it("records an execution with the backend payload", async () => {
    let posted: unknown;
    stubApi("Tester", (req) => {
      if (req.path === "/test-cases/4/executions" && req.method === "POST") {
        posted = req.body;
        return json({ id: 1, test_case_id: 4, executed_by: 2, result: "Fail", environment: "staging", build_version: "", notes: "", executed_at: "2026-01-02T00:00:00Z" }, 201);
      }
      if (req.path === "/test-cases/4") return json({ ...testCase, requirements: [], latest_execution: null });
      if (req.path === "/executions") return json(page([]));
      if (req.path === "/test-cases") return json(page([testCase]));
    });
    renderApp("/test-cases");
    await userEvent.click(await screen.findByRole("button", { name: "View TC-004" }));
    const panel = await screen.findByRole("region", { name: "Details for TC-004" });
    expect(await within(panel).findByText("This test case has not been executed.")).toBeInTheDocument();
    await userEvent.selectOptions(within(panel).getByLabelText(/Result/), "Fail");
    await userEvent.type(within(panel).getByLabelText("Environment"), "staging");
    await userEvent.click(within(panel).getByRole("button", { name: "Record result" }));
    await waitFor(() => expect(posted).toEqual({ result: "Fail", environment: "staging", build_version: "", notes: "" }));
  });

  it("rejects overlong environment before calling the API", async () => {
    const fetchMock = stubApi("Tester", (req) => {
      if (req.path === "/test-cases/4") return json({ ...testCase, requirements: [], latest_execution: null });
      if (req.path === "/executions") return json(page([]));
      if (req.path === "/test-cases") return json(page([testCase]));
    });
    renderApp("/test-cases");
    await userEvent.click(await screen.findByRole("button", { name: "View TC-004" }));
    const panel = await screen.findByRole("region", { name: "Details for TC-004" });
    await userEvent.click(await within(panel).findByLabelText("Environment"));
    await userEvent.paste("e".repeat(101));
    await userEvent.click(within(panel).getByRole("button", { name: "Record result" }));
    expect(screen.getByText("Environment must be 100 characters or fewer.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toBe(false);
  });

  it("lists executions with filters", async () => {
    const fetchMock = stubApi("Tester", (req) =>
      req.path === "/executions"
        ? json(page([{ id: 9, test_case_id: 4, executed_by: 2, result: "Pass", environment: "qa", build_version: "1.0", notes: "", executed_at: "2026-01-02T00:00:00Z" }]))
        : undefined,
    );
    renderApp("/executions");
    expect(await screen.findByRole("rowheader", { name: "9" })).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Result"), "Fail");
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).includes("result=Fail"))).toBe(true));
  });
});

describe("DefectsPage [FR-DEF-01..05]", () => {
  const defect = {
    id: 1, def_key: "DEF-001", title: "Crash on submit", description: "", severity: "High", status: "Open",
    execution_id: null, reported_by: 2, assigned_to: null, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z",
  };

  it("lists defects, and shows an empty state", async () => {
    stubApi("Tester", () => json(page([])));
    renderApp("/defects");
    expect(await screen.findByText("No defects found.")).toBeInTheDocument();
  });

  it("validates numeric id fields", async () => {
    const fetchMock = stubApi("Tester", () => json(page([])));
    renderApp("/defects");
    await screen.findByText("No defects found.");
    await userEvent.click(screen.getByRole("button", { name: "New defect" }));
    await userEvent.type(screen.getByLabelText(/Title/), "Bug");
    await userEvent.type(screen.getByLabelText("Execution ID"), "abc");
    await userEvent.click(screen.getByRole("button", { name: "Save defect" }));
    expect(screen.getByText("Execution ID must be a positive whole number.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toBe(false);
  });

  it("creates a defect with null optional ids", async () => {
    let posted: unknown;
    stubApi("Tester", (req) => {
      if (req.path === "/defects" && req.method === "POST") {
        posted = req.body;
        return json({ ...defect, trace: null }, 201);
      }
      return json(page([]));
    });
    renderApp("/defects");
    await screen.findByText("No defects found.");
    await userEvent.click(screen.getByRole("button", { name: "New defect" }));
    await userEvent.type(screen.getByLabelText(/Title/), "Crash on submit");
    await userEvent.click(screen.getByRole("button", { name: "Save defect" }));
    expect(await screen.findByText("Defect saved.")).toBeInTheDocument();
    expect(posted).toEqual({ title: "Crash on submit", description: "", severity: "Medium", execution_id: null, assigned_to: null });
  });

  it("offers only allowed transitions and posts the chosen status", async () => {
    let posted: unknown;
    stubApi("Tester", (req) => {
      if (req.path === "/defects/1/transition") {
        posted = req.body;
        return json({ ...defect, status: "Resolved", trace: null });
      }
      if (req.path === "/defects/1") return json({ ...defect, trace: null });
      if (req.path === "/defects") return json(page([defect]));
    });
    renderApp("/defects");
    await userEvent.click(await screen.findByRole("button", { name: "View DEF-001" }));
    const panel = await screen.findByRole("region", { name: "Details for DEF-001" });
    expect(within(panel).getByRole("button", { name: "Move to In Progress" })).toBeInTheDocument();
    expect(within(panel).queryByRole("button", { name: "Move to Closed" })).not.toBeInTheDocument();
    await userEvent.click(within(panel).getByRole("button", { name: "Move to Resolved" }));
    await waitFor(() => expect(posted).toEqual({ status: "Resolved" }));
  });

  it("shows the server message when a transition is rejected", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/defects/1/transition") return apiError(422, "validation_error", "Transition Open → Resolved is not allowed");
      if (req.path === "/defects/1") return json({ ...defect, trace: null });
      if (req.path === "/defects") return json(page([defect]));
    });
    renderApp("/defects");
    await userEvent.click(await screen.findByRole("button", { name: "View DEF-001" }));
    await userEvent.click(await screen.findByRole("button", { name: "Move to Resolved" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Transition Open → Resolved is not allowed");
  });

  it("lets Admins delete after confirmation", async () => {
    let deleted = false;
    vi.spyOn(window, "confirm").mockReturnValue(true);
    stubApi("Admin", (req) => {
      if (req.path === "/defects/1" && req.method === "DELETE") {
        deleted = true;
        return noContent();
      }
      if (req.path === "/defects") return json(page(deleted ? [] : [defect]));
    });
    renderApp("/defects");
    await userEvent.click(await screen.findByRole("button", { name: "Delete DEF-001" }));
    expect(await screen.findByText("DEF-001 deleted.")).toBeInTheDocument();
  });
});

describe("UsersPage (Admin) [FR-AUTH-07]", () => {
  const admin = { id: 1, username: "admin1", email: "a@example.test", role: "Admin", is_active: true, created_at: "2026-01-01T00:00:00Z" };

  it("validates the new-user form including the 12-character password rule", async () => {
    const fetchMock = stubApi("Admin", () => json(page([admin])));
    renderApp("/users");
    await userEvent.click(await screen.findByRole("button", { name: "New user" }));
    await userEvent.type(screen.getByLabelText(/Username/), "new.user");
    await userEvent.type(screen.getByLabelText(/Email/), "new.user@example.test");
    await userEvent.type(screen.getByLabelText(/Initial password/), "short");
    await userEvent.click(screen.getByRole("button", { name: "Create user" }));
    expect(screen.getByText("Password must be at least 12 characters.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toBe(false);
  });

  it("creates a user and shows a conflict error for duplicates", async () => {
    let attempts = 0;
    stubApi("Admin", (req) => {
      if (req.path === "/users" && req.method === "POST") {
        attempts += 1;
        return attempts === 1 ? apiError(409, "conflict", "Username or email already exists") : json({ ...admin, id: 3, username: "new.user", role: "Tester" }, 201);
      }
      if (req.path === "/users") return json(page([admin]));
    });
    renderApp("/users");
    await userEvent.click(await screen.findByRole("button", { name: "New user" }));
    await userEvent.type(screen.getByLabelText(/Username/), "new.user");
    await userEvent.type(screen.getByLabelText(/Email/), "new.user@example.test");
    await userEvent.type(screen.getByLabelText(/Initial password/), "synthetic-pass-123");
    await userEvent.click(screen.getByRole("button", { name: "Create user" }));
    expect(await screen.findByText("Username or email already exists")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Create user" }));
    expect(await screen.findByText("User created.")).toBeInTheDocument();
  });
});

describe("ReportsPage CSV export [FR-EXP-01, FR-EXP-03]", () => {
  const originalCreate = URL.createObjectURL;
  const originalRevoke = URL.revokeObjectURL;

  afterEach(() => {
    URL.createObjectURL = originalCreate;
    URL.revokeObjectURL = originalRevoke;
  });

  function stubDownloadApis() {
    const createObjectURL = vi.fn(() => "blob:test");
    const revokeObjectURL = vi.fn();
    URL.createObjectURL = createObjectURL;
    URL.revokeObjectURL = revokeObjectURL;
    const clicks: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      clicks.push(this.download);
    });
    // Capture the delayed revoke instead of leaving a real 10 s timer pending; other timers stay real
    // so findBy*/waitFor/userEvent keep working. Restored by vi.restoreAllMocks in setup.ts.
    const realSetTimeout = window.setTimeout.bind(window);
    const pendingRevokes: Array<() => void> = [];
    vi.spyOn(window, "setTimeout").mockImplementation(((handler: TimerHandler, timeout?: number, ...args: unknown[]) => {
      if (timeout === REVOKE_DELAY_MS) {
        pendingRevokes.push(handler as () => void);
        return 0;
      }
      return realSetTimeout(handler, timeout, ...args);
    }) as typeof window.setTimeout);
    const flushRevokes = () => pendingRevokes.splice(0).forEach((fn) => fn());
    return { createObjectURL, revokeObjectURL, clicks, pendingRevokes, flushRevokes };
  }

  it("downloads each report through an authenticated request (token in header, not URL)", async () => {
    const downloads = stubDownloadApis();
    const fetchMock = stubApi("Tester", (req) => {
      if (req.path === "/exports/traceability.csv") {
        return new Response("req_key,tc_key\r\n", { status: 200, headers: { "Content-Disposition": 'attachment; filename="traceability.csv"' } });
      }
    });
    renderApp("/reports");
    await userEvent.click(await screen.findByRole("button", { name: "Export Traceability matrix CSV" }));
    expect(await screen.findByText("Downloaded traceability.csv.")).toBeInTheDocument();
    const call = fetchMock.mock.calls.find(([u]) => String(u).includes("/exports/"))!;
    expect(String(call[0])).toBe("http://api.test/api/v1/exports/traceability.csv");
    expect(String(call[0])).not.toContain(TEST_TOKEN);
    expect(new Headers((call[1] as RequestInit).headers).get("Authorization")).toBe(`Bearer ${TEST_TOKEN}`);
    expect(downloads.createObjectURL).toHaveBeenCalledTimes(1);
    expect(downloads.clicks).toEqual(["traceability.csv"]);
    // The object URL is released only after the delay (captured above, so no real timer leaks).
    expect(downloads.revokeObjectURL).not.toHaveBeenCalled();
    expect(downloads.pendingRevokes).toHaveLength(1);
    downloads.flushRevokes();
    expect(downloads.revokeObjectURL).toHaveBeenCalledWith("blob:test");
  });

  it("offers all five exports", async () => {
    stubApi("Tester", () => undefined);
    renderApp("/reports");
    for (const label of ["Requirements", "Test cases", "Executions", "Defects", "Traceability matrix"]) {
      expect(await screen.findByRole("button", { name: `Export ${label} CSV` })).toBeEnabled();
    }
  });

  it("shows an error and does not save a file when the export fails", async () => {
    const downloads = stubDownloadApis();
    stubApi("Tester", (req) => (req.path.startsWith("/exports/") ? apiError(403, "forbidden", "Insufficient permissions") : undefined));
    renderApp("/reports");
    await userEvent.click(await screen.findByRole("button", { name: "Export Defects CSV" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/do not have permission/i);
    expect(downloads.createObjectURL).not.toHaveBeenCalled();
  });
});

describe("AccountPage [FR-AUTH-01]", () => {
  it("validates password confirmation and shows wrong-current-password without signing out", async () => {
    stubApi("Tester", (req) => (req.path === "/auth/change-password" ? apiError(401, "invalid_credentials", "Current password is incorrect") : undefined));
    renderApp("/account");
    await userEvent.type(await screen.findByLabelText(/Current password/), "old-password-value");
    await userEvent.type(screen.getByLabelText("New password *"), "new-password-123");
    await userEvent.type(screen.getByLabelText(/Confirm new password/), "different-password");
    await userEvent.click(screen.getByRole("button", { name: "Change password" }));
    expect(screen.getByText("Passwords do not match.")).toBeInTheDocument();

    await userEvent.clear(screen.getByLabelText(/Confirm new password/));
    await userEvent.type(screen.getByLabelText(/Confirm new password/), "new-password-123");
    await userEvent.click(screen.getByRole("button", { name: "Change password" }));
    expect(await screen.findByText("Current password is incorrect")).toBeInTheDocument();
    expect(screen.getByText("tester1 (Tester)")).toBeInTheDocument();
  });
});
