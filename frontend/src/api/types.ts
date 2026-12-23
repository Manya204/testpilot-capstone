/** Types mirroring the backend contract (backend/app/schemas, services, repositories). */

export type Priority = "Low" | "Medium" | "High" | "Critical";
export type Role = "Admin" | "Tester";
export type RequirementStatus = "Draft" | "Approved" | "Implemented" | "Retired";
export type TestCaseStatus = "Draft" | "Ready" | "Deprecated";
export type Result = "Pass" | "Fail" | "Blocked" | "Skipped";
export type DefectStatus = "Open" | "In Progress" | "Resolved" | "Closed" | "Reopened";

export const PRIORITIES: Priority[] = ["Low", "Medium", "High", "Critical"];
export const ROLES: Role[] = ["Admin", "Tester"];
export const REQUIREMENT_STATUSES: RequirementStatus[] = ["Draft", "Approved", "Implemented", "Retired"];
export const TEST_CASE_STATUSES: TestCaseStatus[] = ["Draft", "Ready", "Deprecated"];
export const RESULTS: Result[] = ["Pass", "Fail", "Blocked", "Skipped"];
export const DEFECT_STATUSES: DefectStatus[] = ["Open", "In Progress", "Resolved", "Closed", "Reopened"];

/** Mirrors backend services/defects.py ALLOWED_TRANSITIONS (server remains the authority). */
export const DEFECT_TRANSITIONS: Record<DefectStatus, DefectStatus[]> = {
  Open: ["In Progress", "Resolved"],
  "In Progress": ["Resolved"],
  Resolved: ["Closed", "Reopened"],
  Closed: ["Reopened"],
  Reopened: ["In Progress"],
};

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface SessionUser {
  id: number;
  username: string;
  role: Role;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: SessionUser;
}

export interface User {
  id: number;
  username: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
}

export interface LinkedTestCase {
  id: number;
  tc_key: string;
  title: string;
  status: TestCaseStatus;
}

export interface Requirement {
  id: number;
  req_key: string;
  title: string;
  description: string;
  priority: Priority;
  status: RequirementStatus;
  created_by: number;
  created_at: string;
  updated_at: string;
  linked_test_case_count: number;
  test_cases?: LinkedTestCase[];
}

export interface TraceabilityCase {
  id: number;
  tc_key: string;
  title: string;
  latest_execution: { id: number; result: Result; executed_at: string } | null;
}

export interface Traceability {
  requirement: { id: number; req_key: string; title: string };
  test_cases: TraceabilityCase[];
}

export interface TestCase {
  id: number;
  tc_key: string;
  title: string;
  preconditions: string;
  steps: string;
  expected_result: string;
  priority: Priority;
  status: TestCaseStatus;
  created_by: number;
  created_at: string;
  updated_at: string;
  requirements?: { id: number; req_key: string; title: string }[];
  latest_execution?: { id: number; result: Result; executed_at: string } | null;
}

export interface Execution {
  id: number;
  test_case_id: number;
  executed_by: number;
  result: Result;
  environment: string;
  build_version: string;
  notes: string;
  executed_at: string;
  defects?: { id: number; def_key: string; title: string; status: DefectStatus }[];
}

export interface Defect {
  id: number;
  def_key: string;
  title: string;
  description: string;
  severity: Priority;
  status: DefectStatus;
  execution_id: number | null;
  reported_by: number;
  assigned_to: number | null;
  created_at: string;
  updated_at: string;
  trace?: {
    execution: { id: number; result: Result; executed_at: string };
    test_case: { id: number; tc_key: string; title: string };
    requirements: { id: number; req_key: string; title: string }[];
  } | null;
}

export interface DashboardSummary {
  totals: { requirements: number; test_cases: number; executions: number; open_defects: number };
  requirement_coverage_pct: number | null;
  pass_rate_pct: number | null;
  latest_results: Record<Result | "NotRun", number>;
  defects_by_severity: Record<Priority, number>;
  defects_by_status: Record<DefectStatus, number>;
}
