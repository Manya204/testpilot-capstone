# TestPilot MVP — API Specification

- **Source:** GitHub Issue #5
- **Status:** Proposed contract; **no endpoints are implemented**. All paths are *planned* and may change before implementation.
- Base path: `/api/v1`. JSON UTF-8 unless stated. Timestamps UTC ISO-8601.
- Auth: `Authorization: Bearer <token>` on everything except `POST /auth/login`.
- Roles: **A** = Admin, **T** = Tester. See [RBAC matrix](architecture.md#6-rbac-permission-matrix).
- All examples use synthetic data.

## 1. Conventions

**Error format**

```json
{ "error": { "code": "validation_error", "message": "Human readable", "details": [] } }
```

| Status | Meaning |
|--------|---------|
| 400 | Malformed request |
| 401 | Missing/invalid/expired/revoked token, bad credentials |
| 403 | Role not permitted, or inactive user |
| 404 | Not found |
| 409 | Conflict (duplicate, delete blocked by references) |
| 422 | Validation failure / invalid state transition |
| 429 | [PROPOSED] throttled |

**Pagination:** `?limit=` (default 25, max 100) and `?offset=` (default 0). List response:
`{ "items": [...], "total": 0, "limit": 25, "offset": 0 }`.

**Enumerations:** priority/severity `Low|Medium|High|Critical`; requirement status `Draft|Approved|Implemented|Retired`; test case status `Draft|Ready|Deprecated`; result `Pass|Fail|Blocked|Skipped`; defect status `Open|In Progress|Resolved|Closed|Reopened`.

## 2. Authentication

| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| POST | `/auth/login` | public | Exchange credentials for a session |
| POST | `/auth/logout` | A,T | Revoke current session |
| GET | `/auth/me` | A,T | Current user |
| POST | `/auth/change-password` | A,T | Change own password; revokes other sessions |

`POST /auth/login`
```json
// request
{ "username": "tester.demo", "password": "<provided at runtime>" }
// 200
{ "access_token": "<opaque>", "token_type": "Bearer", "expires_at": "2025-01-01T16:00:00Z",
  "user": { "id": 2, "username": "tester.demo", "role": "Tester" } }
// 401
{ "error": { "code": "invalid_credentials", "message": "Invalid username or password" } }
```

`POST /auth/change-password` body: `{ "current_password": "...", "new_password": "..." }` → 204. Password policy: min 12 characters [ASSUMPTION].

## 3. Users (Admin)

| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| GET | `/users` | A | List users |
| POST | `/users` | A | Create user |
| GET | `/users/{id}` | A | Get user |
| PATCH | `/users/{id}` | A | Update email, role, `is_active` |
| POST | `/users/{id}/revoke-sessions` | A | Revoke all sessions of user (204) |
| POST | `/users/{id}/reset-password` | A | Set new password (204) [ASSUMPTION] |

Create body: `{ "username", "email", "password", "role": "Tester" }` → 201 user object (never includes `password_hash`).
Rules: 409 on duplicate username/email; 422 if the change would leave zero active Admins.

User object: `{ "id", "username", "email", "role", "is_active", "created_at" }`.

## 4. Requirements

| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| GET | `/requirements` | A,T | List; filters `status`, `priority`, `q` |
| POST | `/requirements` | A,T | Create |
| GET | `/requirements/{id}` | A,T | Detail incl. linked test cases |
| PATCH | `/requirements/{id}` | A,T | Update |
| DELETE | `/requirements/{id}` | A | Delete (409 if linked) |
| PUT | `/requirements/{id}/test-cases/{tc_id}` | A,T | Link (409 if exists → idempotent 200 [ASSUMPTION]) |
| DELETE | `/requirements/{id}/test-cases/{tc_id}` | A,T | Unlink |
| GET | `/requirements/{id}/traceability` | A,T | Test cases with latest execution |

Create: `{ "title": "User can log in", "description": "...", "priority": "High", "status": "Draft" }` → 201
```json
{ "id": 1, "req_key": "REQ-001", "title": "User can log in", "description": "...",
  "priority": "High", "status": "Draft", "created_by": 1,
  "created_at": "...", "updated_at": "...", "linked_test_case_count": 0 }
```

Traceability response:
```json
{ "requirement": { "id": 1, "req_key": "REQ-001", "title": "..." },
  "test_cases": [ { "id": 3, "tc_key": "TC-003", "title": "...",
    "latest_execution": { "id": 9, "result": "Pass", "executed_at": "..." } } ] }
```
`latest_execution` is `null` when never executed.

## 5. Test cases

| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| GET | `/test-cases` | A,T | Filters `status`, `priority`, `requirement_id`, `q` |
| POST | `/test-cases` | A,T | Create; optional `requirement_ids: []` |
| GET | `/test-cases/{id}` | A,T | Detail with requirements and latest result |
| PATCH | `/test-cases/{id}` | A,T | Update |
| DELETE | `/test-cases/{id}` | A | 409 if executions or links exist |

Create: `{ "title", "preconditions", "steps", "expected_result", "priority", "status", "requirement_ids": [1] }` → 201 object with `tc_key`. Unknown `requirement_ids` → 422.

## 6. Executions

| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| GET | `/executions` | A,T | Filters `test_case_id`, `result`, `executed_by`, `from`, `to` |
| POST | `/test-cases/{id}/executions` | A,T | Record execution (executor = session user) |
| GET | `/executions/{id}` | A,T | Detail with linked defects |
| DELETE | `/executions/{id}` | A | 409 if defects reference it |

Create: `{ "result": "Fail", "environment": "staging-demo", "build_version": "0.1.0", "notes": "..." }` → 201
```json
{ "id": 9, "test_case_id": 3, "executed_by": 2, "result": "Fail",
  "environment": "staging-demo", "build_version": "0.1.0", "notes": "...", "executed_at": "..." }
```
No `PUT/PATCH` (immutable). Deprecated test cases cannot be executed → 422 [ASSUMPTION].

## 7. Defects

| Method | Path | Roles | Description |
|--------|------|-------|-------------|
| GET | `/defects` | A,T | Filters `status`, `severity`, `assigned_to`, `execution_id` |
| POST | `/defects` | A,T | Create; optional `execution_id`, `assigned_to` |
| GET | `/defects/{id}` | A,T | Detail incl. trace (execution → test case → requirements) |
| PATCH | `/defects/{id}` | A,T | Update fields, assignment |
| POST | `/defects/{id}/transition` | A,T | `{ "status": "Resolved" }` |
| DELETE | `/defects/{id}` | A | Delete |

Allowed transitions: `Open→In Progress`, `In Progress→Resolved`, `Open→Resolved`, `Resolved→Closed`, `Resolved→Reopened`, `Closed→Reopened`, `Reopened→In Progress`. Others → 422. [ASSUMPTION]

## 8. Dashboard

| Method | Path | Roles |
|--------|------|-------|
| GET | `/dashboard/summary` | A,T |

```json
{ "totals": { "requirements": 10, "test_cases": 25, "executions": 60, "open_defects": 4 },
  "requirement_coverage_pct": 80.0,
  "pass_rate_pct": 72.5,
  "latest_results": { "Pass": 18, "Fail": 5, "Blocked": 1, "Skipped": 0, "NotRun": 1 },
  "defects_by_severity": { "Low": 1, "Medium": 2, "High": 1, "Critical": 0 },
  "defects_by_status": { "Open": 2, "In Progress": 1, "Resolved": 1, "Closed": 0, "Reopened": 0 } }
```
Metrics definitions: see FR-DASH in [requirements.md](requirements.md). Empty database returns zeros, with percentages `null` (not NaN).

## 9. CSV export

| Method | Path | Roles |
|--------|------|-------|
| GET | `/exports/requirements.csv` | A,T |
| GET | `/exports/test-cases.csv` | A,T |
| GET | `/exports/executions.csv` | A,T |
| GET | `/exports/defects.csv` | A,T |
| GET | `/exports/traceability.csv` | A,T |

Response: `200 text/csv; charset=utf-8`, `Content-Disposition: attachment; filename="traceability.csv"`. Same filters as the corresponding list endpoint. Cells starting with `= + - @` are prefixed with `'`. Traceability columns: `req_key, req_title, tc_key, tc_title, latest_result, latest_executed_at, open_defect_keys`.

## 10. Health

`GET /health` (public) → `{ "status": "ok" }` [PROPOSED].

## 11. Open points

- Token transport via header only (no cookies), so CSRF is not applicable [ASSUMPTION].
- Rate limiting is proposed, not committed.
- OpenAPI generated by FastAPI should become the source of truth once code exists; update this document then.
