import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { apiError, json, noContent, page, renderApp, stubApi, type FakeRequest } from "../test/helpers";

const TS = "2026-01-01T00:00:00Z";

const req1 = {
  id: 1, req_key: "REQ-001", title: "User can log in", description: "", priority: "High", status: "Approved",
  created_by: 1, created_at: TS, updated_at: TS, linked_test_case_count: 1,
};
const req2 = { ...req1, id: 2, req_key: "REQ-002", title: "User can log out" };

const tc4 = {
  id: 4, tc_key: "TC-004", title: "Login rejects bad password", preconditions: "", steps: "1. Open login", expected_result: "Error shown",
  priority: "High", status: "Ready", created_by: 1, created_at: TS, updated_at: TS,
};
const tc5 = { ...tc4, id: 5, tc_key: "TC-005", title: "Logout works" };

const defect1 = {
  id: 1, def_key: "DEF-001", title: "Crash on submit", description: "", severity: "High", status: "Open",
  execution_id: 7, reported_by: 2, assigned_to: 3, created_at: TS, updated_at: TS,
};

function wrote(calls: unknown[][], method: string, pathPart: string): boolean {
  return calls.some(([url, init]) => String(url).includes(pathPart) && (init as RequestInit | undefined)?.method === method);
}

function offsetOf(req: FakeRequest): number {
  return Number(req.url.searchParams.get("offset") ?? 0);
}

describe("Requirements management [FR-REQ-01..05]", () => {
  it("deletes after confirmation and reports the success message (Admin)", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    let deleted = false;
    stubApi("Admin", (req) => {
      if (req.path === "/requirements/1" && req.method === "DELETE") {
        deleted = true;
        return noContent();
      }
      if (req.path === "/requirements") return json(page(deleted ? [] : [req1]));
    });
    renderApp("/requirements");
    await userEvent.click(await screen.findByRole("button", { name: "Delete REQ-001" }));
    expect(await screen.findByText("REQ-001 deleted.")).toBeInTheDocument();
    expect(await screen.findByText("No requirements found.")).toBeInTheDocument();
  });

  it("does not call DELETE when the confirmation is cancelled", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(false);
    const fetchMock = stubApi("Admin", (req) => (req.path === "/requirements" ? json(page([req1])) : undefined));
    renderApp("/requirements");
    await userEvent.click(await screen.findByRole("button", { name: "Delete REQ-001" }));
    expect(wrote(fetchMock.mock.calls, "DELETE", "/requirements/1")).toBe(false);
  });

  it("shows the server's 409 message when a linked requirement cannot be deleted", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    stubApi("Admin", (req) => {
      if (req.method === "DELETE") return apiError(409, "conflict", "Requirement has linked test cases");
      if (req.path === "/requirements") return json(page([req1]));
    });
    renderApp("/requirements");
    await userEvent.click(await screen.findByRole("button", { name: "Delete REQ-001" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Requirement has linked test cases");
    expect(screen.getByRole("rowheader", { name: "REQ-001" })).toBeInTheDocument();
  });

  it("edits a requirement and PATCHes the changed form values", async () => {
    let patched: unknown;
    stubApi("Tester", (req) => {
      if (req.path === "/requirements/1" && req.method === "PATCH") {
        patched = req.body;
        return json({ ...req1, title: "Renamed" });
      }
      if (req.path === "/requirements") return json(page([req1]));
    });
    renderApp("/requirements");
    await userEvent.click(await screen.findByRole("button", { name: "Edit REQ-001" }));
    const title = screen.getByLabelText(/Title/);
    expect(title).toHaveValue("User can log in");
    await userEvent.clear(title);
    await userEvent.type(title, "Renamed");
    await userEvent.click(screen.getByRole("button", { name: "Save requirement" }));
    expect(await screen.findByText("Requirement saved.")).toBeInTheDocument();
    expect(patched).toEqual({ title: "Renamed", description: "", priority: "High", status: "Approved" });
  });

  it("requests the next page with the right offset", async () => {
    const fetchMock = stubApi("Tester", (req) => {
      if (req.path === "/requirements") return json(page([offsetOf(req) === 0 ? req1 : req2], { total: 30, offset: offsetOf(req) }));
    });
    renderApp("/requirements");
    await screen.findByRole("rowheader", { name: "REQ-001" });
    expect(screen.getByText("1–25 of 30")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByRole("rowheader", { name: "REQ-002" })).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("offset=25"))).toBe(true);
    expect(screen.getByRole("button", { name: "Previous" })).toBeEnabled();
  });

  it("steps back a page when the last row of the last page is deleted (M-1)", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    let deleted = false;
    stubApi("Admin", (req) => {
      if (req.method === "DELETE") {
        deleted = true;
        return noContent();
      }
      if (req.path === "/requirements") {
        const offset = offsetOf(req);
        if (!deleted) return json(page([offset === 0 ? req1 : req2], { total: 26, offset }));
        return json(page(offset === 0 ? [req1] : [], { total: 25, offset }));
      }
    });
    renderApp("/requirements");
    await userEvent.click(await screen.findByRole("button", { name: "Next" }));
    await userEvent.click(await screen.findByRole("button", { name: "Delete REQ-002" }));
    expect(await screen.findByRole("rowheader", { name: "REQ-001" })).toBeInTheDocument();
    expect(screen.queryByText("No requirements found.")).not.toBeInTheDocument();
  });

  it("debounces search so typing sends one request, not one per keystroke (L-3)", async () => {
    const fetchMock = stubApi("Tester", (req) => (req.path === "/requirements" ? json(page([])) : undefined));
    renderApp("/requirements");
    await screen.findByText("No requirements found.");
    await userEvent.type(screen.getByLabelText("Search"), "abc");
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).includes("q=abc"))).toBe(true));
    const queries = fetchMock.mock.calls
      .map(([u]) => new URL(String(u)))
      .filter((u) => u.pathname.endsWith("/requirements"))
      .map((u) => u.searchParams.get("q"));
    expect(queries).not.toContain("a");
    expect(queries).not.toContain("ab");
  });

  describe("detail panel", () => {
    const trace = {
      requirement: { id: 1, req_key: "REQ-001", title: "User can log in" },
      test_cases: [{ id: 3, tc_key: "TC-003", title: "Login works", latest_execution: { id: 9, result: "Pass", executed_at: TS } }],
    };

    it("unlinks a test case, summarises coverage and keeps focus in the panel (FR-REQ-05, L-1)", async () => {
      const fetchMock = stubApi("Tester", (req) => {
        if (req.path === "/requirements/1/test-cases/3" && req.method === "DELETE") return noContent();
        if (req.path === "/requirements/1/traceability") return json(trace);
        if (req.path === "/requirements/1") return json({ ...req1, test_cases: [{ id: 3, tc_key: "TC-003", title: "Login works", status: "Ready" }] });
        if (req.path === "/test-cases") return json(page([]));
        if (req.path === "/requirements") return json(page([req1]));
      });
      renderApp("/requirements");
      await userEvent.click(await screen.findByRole("button", { name: "View REQ-001" }));
      const panel = await screen.findByRole("region", { name: "Traceability for REQ-001" });
      expect(within(panel).getByText("Coverage: 1 linked test case(s), 1 executed, 1 latest result Pass.")).toBeInTheDocument();
      await userEvent.click(within(panel).getByRole("button", { name: "Unlink TC-003" }));
      await waitFor(() => expect(wrote(fetchMock.mock.calls, "DELETE", "/requirements/1/test-cases/3")).toBe(true));
      await waitFor(() => expect(panel).toHaveFocus());
    });

    it("warns when the test case picker is truncated at 100 records (M-2)", async () => {
      stubApi("Tester", (req) => {
        if (req.path === "/requirements/1/traceability") return json({ ...trace, test_cases: [] });
        if (req.path === "/requirements/1") return json({ ...req1, test_cases: [] });
        if (req.path === "/test-cases") return json(page([tc4], { total: 150, limit: 100 }));
        if (req.path === "/requirements") return json(page([req1]));
      });
      renderApp("/requirements");
      await userEvent.click(await screen.findByRole("button", { name: "View REQ-001" }));
      expect(await screen.findByText(/Only the first 100 of 150 test cases/)).toBeInTheDocument();
    });

    it("hides the old record while another one loads (M-7)", async () => {
      let release: () => void = () => undefined;
      const gate = new Promise<void>((resolve) => {
        release = resolve;
      });
      stubApi("Tester", (req) => {
        if (req.path === "/requirements/1/traceability") return json({ ...trace, test_cases: [] });
        if (req.path === "/requirements/2/traceability") return json({ requirement: { id: 2, req_key: "REQ-002", title: req2.title }, test_cases: [] });
        if (req.path === "/requirements/1") return json({ ...req1, test_cases: [] });
        if (req.path === "/requirements/2") return gate.then(() => json({ ...req2, test_cases: [] }));
        if (req.path === "/test-cases") return json(page([]));
        if (req.path === "/requirements") return json(page([req1, req2]));
      });
      renderApp("/requirements");
      await userEvent.click(await screen.findByRole("button", { name: "View REQ-001" }));
      await screen.findByRole("region", { name: "Traceability for REQ-001" });
      await userEvent.click(screen.getByRole("button", { name: "View REQ-002" }));
      expect(await screen.findByText("Loading requirement…")).toBeInTheDocument();
      expect(screen.queryByRole("region", { name: "Traceability for REQ-001" })).not.toBeInTheDocument();
      release();
      expect(await screen.findByRole("region", { name: "Traceability for REQ-002" })).toBeInTheDocument();
    });
  });
});

describe("Test case management [FR-TC-01..04, FR-EXE-01]", () => {
  it("edits a test case and PATCHes without requirement_ids", async () => {
    let patched: Record<string, unknown> | undefined;
    stubApi("Tester", (req) => {
      if (req.path === "/test-cases/4" && req.method === "PATCH") {
        patched = req.body as Record<string, unknown>;
        return json({ ...tc4, title: "Renamed" });
      }
      if (req.path === "/test-cases") return json(page([tc4]));
    });
    renderApp("/test-cases");
    await userEvent.click(await screen.findByRole("button", { name: "Edit TC-004" }));
    const title = screen.getByLabelText(/Title/);
    await userEvent.clear(title);
    await userEvent.type(title, "Renamed");
    await userEvent.click(screen.getByRole("button", { name: "Save test case" }));
    expect(await screen.findByText("Test case saved.")).toBeInTheDocument();
    expect(patched).toMatchObject({ title: "Renamed", steps: "1. Open login", expected_result: "Error shown" });
    expect(patched).not.toHaveProperty("requirement_ids");
  });

  it("creates a test case linked to the selected requirement (FR-TC-02)", async () => {
    let posted: unknown;
    stubApi("Tester", (req) => {
      if (req.path === "/test-cases" && req.method === "POST") {
        posted = req.body;
        return json(tc4, 201);
      }
      if (req.path === "/requirements") return json(page([req1]));
      if (req.path === "/test-cases") return json(page([]));
    });
    renderApp("/test-cases");
    await screen.findByText("No test cases found.");
    await userEvent.click(screen.getByRole("button", { name: "New test case" }));
    await userEvent.type(screen.getByLabelText(/Title/), "Login works");
    await userEvent.type(screen.getByLabelText(/Steps/), "1. Open");
    await userEvent.type(screen.getByLabelText(/Expected result/), "OK");
    await userEvent.click(await screen.findByRole("checkbox", { name: /REQ-001/ }));
    await userEvent.click(screen.getByRole("button", { name: "Save test case" }));
    expect(await screen.findByText("Test case saved.")).toBeInTheDocument();
    expect(posted).toMatchObject({ title: "Login works", requirement_ids: [1] });
  });

  it("shows the 409 message when a test case with executions is deleted (Admin)", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    stubApi("Admin", (req) => {
      if (req.method === "DELETE") return apiError(409, "conflict", "Test case has executions; deprecate it instead");
      if (req.path === "/test-cases") return json(page([tc4]));
    });
    renderApp("/test-cases");
    await userEvent.click(await screen.findByRole("button", { name: "Delete TC-004" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Test case has executions; deprecate it instead");
  });

  it("filters by requirement using the requirement_id query parameter (M-4)", async () => {
    const fetchMock = stubApi("Tester", (req) => {
      if (req.path === "/requirements") return json(page([req1]));
      if (req.path === "/test-cases") return json(page([]));
    });
    renderApp("/test-cases");
    await screen.findByText("No test cases found.");
    await userEvent.selectOptions(await screen.findByLabelText("Requirement"), "1");
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).includes("requirement_id=1"))).toBe(true));
  });

  it("flags an untraced test case in its detail panel (FR-TC-02)", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/test-cases/4") return json({ ...tc4, requirements: [], latest_execution: null });
      if (req.path === "/executions") return json(page([]));
      if (req.path === "/requirements") return json(page([]));
      if (req.path === "/test-cases") return json(page([tc4]));
    });
    renderApp("/test-cases");
    await userEvent.click(await screen.findByRole("button", { name: "View TC-004" }));
    const panel = await screen.findByRole("region", { name: "Details for TC-004" });
    expect(within(panel).getByText("Untraced:")).toBeInTheDocument();
  });

  it("hides the execution form for a Deprecated test case (FR-EXE-01)", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/test-cases/4") return json({ ...tc4, status: "Deprecated", requirements: [], latest_execution: null });
      if (req.path === "/executions") return json(page([]));
      if (req.path === "/requirements") return json(page([]));
      if (req.path === "/test-cases") return json(page([{ ...tc4, status: "Deprecated" }]));
    });
    renderApp("/test-cases");
    await userEvent.click(await screen.findByRole("button", { name: "View TC-004" }));
    const panel = await screen.findByRole("region", { name: "Details for TC-004" });
    expect(within(panel).getByText("Deprecated test cases cannot be executed.")).toBeInTheDocument();
    expect(within(panel).queryByRole("button", { name: "Record result" })).not.toBeInTheDocument();
  });

  it("resets the execution form when another test case is opened (M-7)", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/test-cases/4") return json({ ...tc4, requirements: [], latest_execution: null });
      if (req.path === "/test-cases/5") return json({ ...tc5, requirements: [], latest_execution: null });
      if (req.path === "/executions") return json(page([]));
      if (req.path === "/requirements") return json(page([]));
      if (req.path === "/test-cases") return json(page([tc4, tc5]));
    });
    renderApp("/test-cases");
    await userEvent.click(await screen.findByRole("button", { name: "View TC-004" }));
    const first = await screen.findByRole("region", { name: "Details for TC-004" });
    await userEvent.type(await within(first).findByLabelText("Environment"), "staging");
    await userEvent.click(screen.getByRole("button", { name: "View TC-005" }));
    const second = await screen.findByRole("region", { name: "Details for TC-005" });
    expect(await within(second).findByLabelText("Environment")).toHaveValue("");
  });
});

describe("Executions [FR-EXE-01, FR-EXE-03]", () => {
  it("sends valid ID filters and ignores invalid ones (M-4)", async () => {
    const fetchMock = stubApi("Tester", (req) => (req.path === "/executions" ? json(page([])) : undefined));
    renderApp("/executions");
    await screen.findByText("No executions found.");
    await userEvent.type(screen.getByLabelText("Filter by test case ID"), "4");
    await userEvent.type(screen.getByLabelText("Filter by executor ID"), "abc");
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).includes("test_case_id=4"))).toBe(true));
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("executed_by"))).toBe(false);
  });

  it("excludes Deprecated test cases from the execute picker", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/test-cases") return json(page([tc4, { ...tc5, status: "Deprecated" }]));
      if (req.path === "/executions") return json(page([]));
    });
    renderApp("/executions");
    await userEvent.click(await screen.findByRole("button", { name: "Record execution" }));
    const select = await screen.findByLabelText("Test case");
    expect(within(select).getByRole("option", { name: /TC-004/ })).toBeInTheDocument();
    expect(within(select).queryByRole("option", { name: /TC-005/ })).not.toBeInTheDocument();
  });

  it("shows the 409 message when an execution referenced by defects is deleted (Admin)", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const execution = { id: 9, test_case_id: 4, executed_by: 2, result: "Fail", environment: "qa", build_version: "1", notes: "", executed_at: TS };
    stubApi("Admin", (req) => {
      if (req.method === "DELETE") return apiError(409, "conflict", "Execution is referenced by defects");
      if (req.path === "/executions") return json(page([execution]));
    });
    renderApp("/executions");
    await userEvent.click(await screen.findByRole("button", { name: "Delete execution 9" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Execution is referenced by defects");
  });
});

describe("Defect management [FR-DEF-01, FR-DEF-03, FR-DEF-04]", () => {
  it("renders the execution → test case → requirements trace", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/defects/1") {
        return json({
          ...defect1,
          trace: {
            execution: { id: 7, result: "Fail", executed_at: TS },
            test_case: { id: 4, tc_key: "TC-004", title: "Login rejects bad password" },
            requirements: [{ id: 1, req_key: "REQ-001", title: "User can log in" }],
          },
        });
      }
      if (req.path === "/defects") return json(page([defect1]));
    });
    renderApp("/defects");
    await userEvent.click(await screen.findByRole("button", { name: "View DEF-001" }));
    const panel = await screen.findByRole("region", { name: "Details for DEF-001" });
    expect(within(panel).getByText(/Execution #7/)).toBeInTheDocument();
    expect(within(panel).getByText("Test case TC-004 — Login rejects bad password")).toBeInTheDocument();
    expect(within(panel).getByText("Requirements: REQ-001 — User can log in")).toBeInTheDocument();
  });

  it("shows 'Not linked to an execution' when the defect has no trace", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/defects/1") return json({ ...defect1, execution_id: null, trace: null });
      if (req.path === "/defects") return json(page([{ ...defect1, execution_id: null }]));
    });
    renderApp("/defects");
    await userEvent.click(await screen.findByRole("button", { name: "View DEF-001" }));
    expect(await screen.findByText("Not linked to an execution.")).toBeInTheDocument();
  });

  it("edits a defect and sends null to clear execution and assignee", async () => {
    let patched: unknown;
    stubApi("Tester", (req) => {
      if (req.path === "/defects/1" && req.method === "PATCH") {
        patched = req.body;
        return json({ ...defect1, execution_id: null, assigned_to: null, trace: null });
      }
      if (req.path === "/defects") return json(page([defect1]));
    });
    renderApp("/defects");
    await userEvent.click(await screen.findByRole("button", { name: "Edit DEF-001" }));
    expect(screen.getByLabelText("Execution ID")).toHaveValue("7");
    await userEvent.clear(screen.getByLabelText("Execution ID"));
    await userEvent.clear(screen.getByLabelText("Assignee user ID"));
    await userEvent.click(screen.getByRole("button", { name: "Save defect" }));
    expect(await screen.findByText("Defect saved.")).toBeInTheDocument();
    expect(patched).toEqual({ title: "Crash on submit", description: "", severity: "High", execution_id: null, assigned_to: null });
  });

  it("explains how Testers obtain the assignee ID (M-3 limitation)", async () => {
    stubApi("Tester", (req) => (req.path === "/defects" ? json(page([])) : undefined));
    renderApp("/defects");
    await screen.findByText("No defects found.");
    await userEvent.click(screen.getByRole("button", { name: "New defect" }));
    expect(screen.getByText(/Only Admins can list users/)).toBeInTheDocument();
  });

  it("filters by assignee ID (M-4)", async () => {
    const fetchMock = stubApi("Tester", (req) => (req.path === "/defects" ? json(page([])) : undefined));
    renderApp("/defects");
    await screen.findByText("No defects found.");
    await userEvent.type(screen.getByLabelText("Filter by assignee ID"), "3");
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).includes("assigned_to=3"))).toBe(true));
  });
});

describe("User administration (Admin) [FR-AUTH-04, FR-AUTH-07]", () => {
  const admin = { id: 1, username: "admin1", email: "a@example.test", role: "Admin", is_active: true, created_at: TS };
  const tester = { id: 3, username: "tester2", email: "t2@example.test", role: "Tester", is_active: true, created_at: TS };

  it("disables role and deactivate controls for the signed-in Admin", async () => {
    stubApi("Admin", (req) => (req.path === "/users" ? json(page([admin, tester])) : undefined));
    renderApp("/users");
    await screen.findByRole("rowheader", { name: "tester2" });
    expect(screen.getByLabelText("Role for admin1")).toBeDisabled();
    expect(screen.getByRole("button", { name: "Deactivate admin1" })).toBeDisabled();
    expect(screen.getByLabelText("Role for tester2")).toBeEnabled();
  });

  it("changes a role with the PATCH payload", async () => {
    let patched: unknown;
    stubApi("Admin", (req) => {
      if (req.path === "/users/3" && req.method === "PATCH") {
        patched = req.body;
        return json({ ...tester, role: "Admin" });
      }
      if (req.path === "/users") return json(page([admin, tester]));
    });
    renderApp("/users");
    await userEvent.selectOptions(await screen.findByLabelText("Role for tester2"), "Admin");
    expect(await screen.findByText("Role updated for tester2.")).toBeInTheDocument();
    expect(patched).toEqual({ role: "Admin" });
  });

  it("deactivates a user", async () => {
    let patched: unknown;
    stubApi("Admin", (req) => {
      if (req.path === "/users/3" && req.method === "PATCH") {
        patched = req.body;
        return json({ ...tester, is_active: false });
      }
      if (req.path === "/users") return json(page([admin, tester]));
    });
    renderApp("/users");
    await userEvent.click(await screen.findByRole("button", { name: "Deactivate tester2" }));
    expect(await screen.findByText("tester2 deactivated.")).toBeInTheDocument();
    expect(patched).toEqual({ is_active: false });
  });

  it("shows the server error when the last active Admin cannot be changed", async () => {
    stubApi("Admin", (req) => {
      if (req.method === "PATCH") return apiError(422, "validation_error", "At least one active Admin must remain");
      if (req.path === "/users") return json(page([admin, { ...tester, role: "Admin" }]));
    });
    renderApp("/users");
    await userEvent.click(await screen.findByRole("button", { name: "Deactivate tester2" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("At least one active Admin must remain");
  });

  it("revokes sessions", async () => {
    const fetchMock = stubApi("Admin", (req) => {
      if (req.path === "/users/3/revoke-sessions" && req.method === "POST") return noContent();
      if (req.path === "/users") return json(page([admin, tester]));
    });
    renderApp("/users");
    await userEvent.click(await screen.findByRole("button", { name: "Revoke sessions for tester2" }));
    expect(await screen.findByText("Sessions revoked for tester2.")).toBeInTheDocument();
    expect(wrote(fetchMock.mock.calls, "POST", "/users/3/revoke-sessions")).toBe(true);
  });

  it("validates then resets a password", async () => {
    let posted: unknown;
    const fetchMock = stubApi("Admin", (req) => {
      if (req.path === "/users/3/reset-password" && req.method === "POST") {
        posted = req.body;
        return noContent();
      }
      if (req.path === "/users") return json(page([admin, tester]));
    });
    renderApp("/users");
    await userEvent.click(await screen.findByRole("button", { name: "Reset password for tester2" }));
    await userEvent.type(screen.getByLabelText(/New password/), "short");
    await userEvent.click(screen.getByRole("button", { name: "Reset password" }));
    expect(screen.getByText("Password must be at least 12 characters.")).toBeInTheDocument();
    expect(wrote(fetchMock.mock.calls, "POST", "/reset-password")).toBe(false);
    await userEvent.clear(screen.getByLabelText(/New password/));
    await userEvent.type(screen.getByLabelText(/New password/), "synthetic-new-pass-1");
    await userEvent.click(screen.getByRole("button", { name: "Reset password" }));
    expect(await screen.findByText(/Password reset for tester2/)).toBeInTheDocument();
    expect(posted).toEqual({ new_password: "synthetic-new-pass-1" });
  });
});

describe("Reports safety note [FR-EXP-02]", () => {
  it("tells users to open exports in Protected View", async () => {
    stubApi("Tester", () => undefined);
    renderApp("/reports");
    expect(await screen.findByText(/Protected View/)).toBeInTheDocument();
  });
});
