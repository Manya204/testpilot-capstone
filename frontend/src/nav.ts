export interface NavItem {
  path: string;
  label: string;
  adminOnly?: boolean;
}

/** Primary navigation; admin-only entries are hidden for Testers (server still enforces RBAC). */
export const NAV_ITEMS: NavItem[] = [
  { path: "/", label: "Dashboard" },
  { path: "/requirements", label: "Requirements" },
  { path: "/test-cases", label: "Test Cases" },
  { path: "/executions", label: "Executions" },
  { path: "/defects", label: "Defects" },
  { path: "/reports", label: "Reports" },
  { path: "/users", label: "Users", adminOnly: true },
  { path: "/account", label: "Account" },
];
