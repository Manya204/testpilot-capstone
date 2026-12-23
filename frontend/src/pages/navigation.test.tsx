import { screen } from "@testing-library/react";
import { emptySummary, json, page, renderApp, stubApi } from "../test/helpers";

describe("role-based navigation [FR-AUTH-05]", () => {
  it("shows every navigation link, including Users, to Admins", async () => {
    stubApi("Admin", (req) => {
      if (req.path === "/dashboard/summary") return json(emptySummary);
    });
    renderApp();
    await screen.findByRole("heading", { name: "Dashboard" });
    const nav = screen.getByRole("navigation", { name: "Main" });
    for (const label of ["Dashboard", "Requirements", "Test Cases", "Executions", "Defects", "Reports", "Users", "Account"]) {
      expect(nav).toContainElement(screen.getByRole("link", { name: label }));
    }
  });

  it("hides the Users link from Testers", async () => {
    stubApi("Tester", (req) => {
      if (req.path === "/dashboard/summary") return json(emptySummary);
    });
    renderApp();
    await screen.findByRole("heading", { name: "Dashboard" });
    expect(screen.queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Reports" })).toBeInTheDocument();
  });

  it("shows a permission message without calling /users for Testers", async () => {
    const fetchMock = stubApi("Tester", () => undefined);
    renderApp("/users");
    expect(await screen.findByText(/do not have permission to manage users/i)).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([u]) => String(u).includes("/users"))).toBe(false);
  });

  it("lists users for Admins", async () => {
    stubApi("Admin", (req) => {
      if (req.path === "/users") {
        return json(page([{ id: 1, username: "admin1", email: "a@example.test", role: "Admin", is_active: true, created_at: "2026-01-01T00:00:00Z" }]));
      }
    });
    renderApp("/users");
    expect(await screen.findByRole("rowheader", { name: "admin1" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Users" })).toHaveAttribute("aria-current", "page");
  });

  it("hides delete actions from Testers and shows them to Admins", async () => {
    const reqs = page([
      { id: 1, req_key: "REQ-001", title: "User can log in", description: "", priority: "High", status: "Draft", created_by: 1, created_at: "", updated_at: "", linked_test_case_count: 0 },
    ]);
    stubApi("Tester", (req) => (req.path === "/requirements" ? json(reqs) : undefined));
    const { unmount } = renderApp("/requirements");
    await screen.findByRole("rowheader", { name: "REQ-001" });
    expect(screen.queryByRole("button", { name: "Delete REQ-001" })).not.toBeInTheDocument();
    unmount();

    stubApi("Admin", (req) => (req.path === "/requirements" ? json(reqs) : undefined));
    renderApp("/requirements");
    expect(await screen.findByRole("button", { name: "Delete REQ-001" })).toBeInTheDocument();
  });

  it("shows a not-found page for unknown routes", async () => {
    stubApi("Tester", () => undefined);
    renderApp("/nope");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeInTheDocument();
  });
});
