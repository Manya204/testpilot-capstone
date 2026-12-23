import { fetchFile, request } from "./client";
import type {
  DashboardSummary,
  Defect,
  DefectStatus,
  Execution,
  LoginResponse,
  Page,
  Priority,
  Requirement,
  RequirementStatus,
  Result,
  Role,
  TestCase,
  TestCaseStatus,
  Traceability,
  User,
} from "./types";

type Paging = { limit?: number; offset?: number };

export const authApi = {
  login: (username: string, password: string) =>
    request<LoginResponse>("/auth/login", { method: "POST", body: { username, password }, auth: false }),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  me: () => request<User>("/auth/me"),
  changePassword: (current_password: string, new_password: string) =>
    request<void>("/auth/change-password", { method: "POST", body: { current_password, new_password } }),
};

export const dashboardApi = {
  summary: () => request<DashboardSummary>("/dashboard/summary"),
};

export interface RequirementFilters extends Paging {
  status?: RequirementStatus | "";
  priority?: Priority | "";
  q?: string;
}
export interface RequirementInput {
  title: string;
  description: string;
  priority: Priority;
  status: RequirementStatus;
}

export const requirementsApi = {
  list: (query: RequirementFilters) => request<Page<Requirement>>("/requirements", { query }),
  get: (id: number) => request<Requirement>(`/requirements/${id}`),
  create: (body: RequirementInput) => request<Requirement>("/requirements", { method: "POST", body }),
  update: (id: number, body: Partial<RequirementInput>) =>
    request<Requirement>(`/requirements/${id}`, { method: "PATCH", body }),
  remove: (id: number) => request<void>(`/requirements/${id}`, { method: "DELETE" }),
  link: (id: number, tcId: number) => request<Requirement>(`/requirements/${id}/test-cases/${tcId}`, { method: "PUT" }),
  unlink: (id: number, tcId: number) => request<void>(`/requirements/${id}/test-cases/${tcId}`, { method: "DELETE" }),
  traceability: (id: number) => request<Traceability>(`/requirements/${id}/traceability`),
};

export interface TestCaseFilters extends Paging {
  status?: TestCaseStatus | "";
  priority?: Priority | "";
  requirement_id?: number | "";
  q?: string;
}
export interface TestCaseInput {
  title: string;
  preconditions: string;
  steps: string;
  expected_result: string;
  priority: Priority;
  status: TestCaseStatus;
}
export interface ExecutionInput {
  result: Result;
  environment: string;
  build_version: string;
  notes: string;
}

export const testCasesApi = {
  list: (query: TestCaseFilters) => request<Page<TestCase>>("/test-cases", { query }),
  get: (id: number) => request<TestCase>(`/test-cases/${id}`),
  create: (body: TestCaseInput & { requirement_ids: number[] }) =>
    request<TestCase>("/test-cases", { method: "POST", body }),
  update: (id: number, body: Partial<TestCaseInput>) => request<TestCase>(`/test-cases/${id}`, { method: "PATCH", body }),
  remove: (id: number) => request<void>(`/test-cases/${id}`, { method: "DELETE" }),
  record: (id: number, body: ExecutionInput) =>
    request<Execution>(`/test-cases/${id}/executions`, { method: "POST", body }),
};

export interface ExecutionFilters extends Paging {
  test_case_id?: number | "";
  result?: Result | "";
  executed_by?: number | "";
  from?: string;
  to?: string;
}

export const executionsApi = {
  list: (query: ExecutionFilters) => request<Page<Execution>>("/executions", { query }),
  get: (id: number) => request<Execution>(`/executions/${id}`),
  remove: (id: number) => request<void>(`/executions/${id}`, { method: "DELETE" }),
};

export interface DefectFilters extends Paging {
  status?: DefectStatus | "";
  severity?: Priority | "";
  assigned_to?: number | "";
  execution_id?: number | "";
}
export interface DefectInput {
  title: string;
  description: string;
  severity: Priority;
  execution_id: number | null;
  assigned_to: number | null;
}

export const defectsApi = {
  list: (query: DefectFilters) => request<Page<Defect>>("/defects", { query }),
  get: (id: number) => request<Defect>(`/defects/${id}`),
  create: (body: DefectInput) => request<Defect>("/defects", { method: "POST", body }),
  update: (id: number, body: Partial<DefectInput>) => request<Defect>(`/defects/${id}`, { method: "PATCH", body }),
  transition: (id: number, status: DefectStatus) =>
    request<Defect>(`/defects/${id}/transition`, { method: "POST", body: { status } }),
  remove: (id: number) => request<void>(`/defects/${id}`, { method: "DELETE" }),
};

export const usersApi = {
  list: (query: Paging) => request<Page<User>>("/users", { query }),
  create: (body: { username: string; email: string; password: string; role: Role }) =>
    request<User>("/users", { method: "POST", body }),
  update: (id: number, body: { email?: string; role?: Role; is_active?: boolean }) =>
    request<User>(`/users/${id}`, { method: "PATCH", body }),
  revokeSessions: (id: number) => request<void>(`/users/${id}/revoke-sessions`, { method: "POST" }),
  resetPassword: (id: number, new_password: string) =>
    request<void>(`/users/${id}/reset-password`, { method: "POST", body: { new_password } }),
};

export type ExportName = "requirements" | "test-cases" | "executions" | "defects" | "traceability";

/** Authenticated CSV download from /exports/{name}.csv. */
export const exportsApi = {
  download: (name: ExportName, query?: object) =>
    fetchFile(`/exports/${name}.csv`, query, `${name}.csv`),
};
