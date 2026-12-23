import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { apiError, emptySummary, json, page, renderApp, stubApi } from "../test/helpers";

const summary = {
  totals: { requirements: 4, test_cases: 10, executions: 12, open_defects: 3 },
  requirement_coverage_pct: 75,
  pass_rate_pct: 62.5,
  latest_results: { Pass: 5, Fail: 2, Blocked: 1, Skipped: 0, NotRun: 2 },
  defects_by_severity: { Low: 1, Medium: 1, High: 1, Critical: 0 },
  defects_by_status: { Open: 2, "In Progress": 1, Resolved: 0, Closed: 0, Reopened: 0 },
};

describe("DashboardPage [FR-DASH-01..05]", () => {
  it("shows a loading state then the metrics", async () => {
    stubApi("Tester", () => json(summary));
    renderApp("/");
    expect(screen.getByRole("status")).toHaveTextContent(/restoring|loading/i);
    expect(await screen.findByText("75%")).toBeInTheDocument();
    expect(screen.getByText("62.5%")).toBeInTheDocument();
    const results = screen.getByRole("region", { name: "Latest result per test case" });
    expect(within(results).getByRole("rowheader", { name: "Not run" })).toBeInTheDocument();
  });

  it("shows an empty state and N/A for null percentages", async () => {
    stubApi("Tester", () => json(emptySummary));
    renderApp("/");
    expect(await screen.findByText(/no data yet/i)).toBeInTheDocument();
    expect(screen.getAllByText("N/A")).toHaveLength(2);
  });

  it("shows an error with retry that reloads", async () => {
    let calls = 0;
    stubApi("Tester", () => (++calls === 1 ? apiError(500, "internal_error", "Internal server error") : json(summary)));
    renderApp("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("Internal server error");
    await userEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByText("75%")).toBeInTheDocument();
  });

  it("shows a permission message on 403", async () => {
    stubApi("Tester", () => apiError(403, "forbidden", "Insufficient permissions"));
    renderApp("/");
    expect(await screen.findByRole("alert")).toHaveTextContent(/do not have permission/i);
  });
});

describe("RequirementsPage [FR-REQ-01..03, FR-REQ-05]", () => {
  const item = {
    id: 1, req_key: "REQ-001", title: "User can log in", description: "", priority: "High", status: "Approved",
    created_by: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z", linked_test_case_count: 1,
  };

  it("renders rows", async () => {
    stubApi("Tester", (req) => (req.path === "/requirements" ? json(page([item])) : undefined));
    renderApp("/requirements");
    expect(await screen.findByRole("rowheader", { name: "REQ-001" })).toBeInTheDocument();
    expect(screen.getByText("User can log in")).toBeInTheDocument();
  });

  it("shows an empty state when nothing matches", async () => {
    stubApi("Tester", () => json(page([])));
    renderApp("/requirements");
    expect(await screen.findByText("No requirements found.")).toBeInTheDocument();
  });

  it("passes filter values to the API", async () => {
    const fetchMock = stubApi("Tester", () => json(page([])));
    renderApp("/requirements");
    await screen.findByText("No requirements found.");
    await userEvent.selectOptions(screen.getByLabelText("Priority"), "Critical");
    await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => String(u).includes("priority=Critical"))).toBe(true));
  });

  it("validates before submit and does not call the API", async () => {
    const fetchMock = stubApi("Tester", () => json(page([])));
    renderApp("/requirements");
    await screen.findByText("No requirements found.");
    await userEvent.click(screen.getByRole("button", { name: "New requirement" }));
    await userEvent.click(screen.getByRole("button", { name: "Save requirement" }));
    expect(screen.getByText("Title is required.")).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([, init]) => (init as RequestInit | undefined)?.method === "POST")).toBe(false);
  });

  it("creates a requirement with the backend payload shape", async () => {
    let posted: unknown;
    stubApi("Tester", (req) => {
      if (req.path === "/requirements" && req.method === "POST") {
        posted = req.body;
        return json({ ...item, id: 2, req_key: "REQ-002" }, 201);
      }
      if (req.path === "/requirements") return json(page([]));
    });
    renderApp("/requirements");
    await screen.findByText("No requirements found.");
    await userEvent.click(screen.getByRole("button", { name: "New requirement" }));
    await userEvent.type(screen.getByLabelText(/Title/), "  Export CSV  ");
    await userEvent.click(screen.getByRole("button", { name: "Save requirement" }));
    expect(await screen.findByText("Requirement saved.")).toBeInTheDocument();
    expect(posted).toEqual({ title: "Export CSV", description: "", priority: "Medium", status: "Draft" });
  });

  it("shows server-side 422 field errors inline", async () => {
    stubApi("Tester", (req) => {
      if (req.method === "POST") {
        return apiError(422, "validation_error", "Request validation failed", [
          { loc: ["body", "title"], message: "String should have at most 200 characters", type: "string_too_long" },
        ]);
      }
      return json(page([]));
    });
    renderApp("/requirements");
    await screen.findByText("No requirements found.");
    await userEvent.click(screen.getByRole("button", { name: "New requirement" }));
    await userEvent.type(screen.getByLabelText(/Title/), "ok");
    await userEvent.click(screen.getByRole("button", { name: "Save requirement" }));
    expect((await screen.findAllByText("String should have at most 200 characters")).length).toBeGreaterThan(0);
  });

  it("shows traceability with latest results and links a test case", async () => {
    let linked = false;
    stubApi("Tester", (req) => {
      if (req.path === "/requirements/1/test-cases/5" && req.method === "PUT") {
        linked = true;
        return json({ ...item, test_cases: [] });
      }
      if (req.path === "/requirements/1/traceability") {
        return json({
          requirement: { id: 1, req_key: "REQ-001", title: "User can log in" },
          test_cases: [{ id: 3, tc_key: "TC-003", title: "Login works", latest_execution: { id: 9, result: "Fail", executed_at: "2026-01-02T00:00:00Z" } }],
        });
      }
      if (req.path === "/requirements/1") return json({ ...item, test_cases: [{ id: 3, tc_key: "TC-003", title: "Login works", status: "Ready" }] });
      if (req.path === "/test-cases") {
        return json(page([
          { id: 3, tc_key: "TC-003", title: "Login works", status: "Ready", priority: "High" },
          { id: 5, tc_key: "TC-005", title: "Logout works", status: "Ready", priority: "Low" },
        ]));
      }
      if (req.path === "/requirements") return json(page([item]));
    });
    renderApp("/requirements");
    await userEvent.click(await screen.findByRole("button", { name: "View REQ-001" }));
    const panel = await screen.findByRole("region", { name: "Traceability for REQ-001" });
    expect(within(panel).getByText("Fail")).toBeInTheDocument();
    const select = within(panel).getByLabelText("Link a test case");
    expect(within(select).queryByRole("option", { name: /TC-003/ })).not.toBeInTheDocument();
    await userEvent.selectOptions(select, "5");
    await userEvent.click(within(panel).getByRole("button", { name: "Link" }));
    await waitFor(() => expect(linked).toBe(true));
  });
});
