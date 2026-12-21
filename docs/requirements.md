# TestPilot MVP — Requirements

- **Source:** GitHub Issue #5 (MVP architecture)
- **Status:** Design only. **No application code is implemented yet.** Everything below is *planned*.
- **Related docs:** [architecture](architecture.md) · [API specification](api-specification.md) · [database schema](database-schema.md) · [test strategy](test-strategy.md)

## Legend

| Tag | Meaning |
|-----|---------|
| **[REQ]** | Requirement stated in the task brief |
| **[ASSUMPTION]** | Decision made by the author, needs confirmation |
| **[PROPOSED]** | Suggested feature not in the brief; needs approval before implementation |

> Note: the text of Issue #5 could not be retrieved while authoring. Requirements derive from the task brief and must be reconciled with the issue.

## 1. Scope

TestPilot MVP is a quality-engineering platform to manage requirements, test cases, executions and defects with end-to-end traceability and quality metrics.

**Technology [REQ]:** React + Vite, Python FastAPI, SQLite via Python `sqlite3`, Pytest, Playwright.
**Out of scope for MVP [REQ]:** paid AI APIs, Docker (deferred to CI/CD phase), additional frameworks.

## 2. Roles

| Role | Description |
|------|-------------|
| Admin | Full access, including user management and deletion of records |
| Tester | Creates and maintains requirements, test cases, executions, defects; read-only on users |

Full permission matrix: see [architecture.md §6](architecture.md#6-rbac-permission-matrix).

## 3. Functional requirements

IDs are used for traceability in tests (`tests` cite these IDs).

### FR-AUTH — Authentication and RBAC

| ID | Requirement | Acceptance criteria |
|----|-------------|---------------------|
| FR-AUTH-01 | Users log in with username and password | Valid credentials return a session token; invalid return 401 with a generic message (no user enumeration) |
| FR-AUTH-02 | Passwords hashed with Argon2id | DB never contains plaintext; `password_hash` begins with `$argon2id$`; verification uses the library's constant-time verify |
| FR-AUTH-03 | Sessions expire | Token past `expires_at` is rejected with 401 |
| FR-AUTH-04 | Sessions are revocable | `POST /auth/logout` sets `revoked_at`; the token is rejected afterwards. Admin can revoke any user's sessions; deactivating a user revokes all their sessions |
| FR-AUTH-05 | Role-based access: Admin, Tester | Forbidden actions return 403 per the RBAC matrix |
| FR-AUTH-06 | No hardcoded credentials | Initial Admin is created from environment variables (`.env`, not committed) via a seed/bootstrap command; `.env.example` has placeholders only |
| FR-AUTH-07 | Admin manages users | Admin can create, deactivate, and change role of users; at least one active Admin must always remain |
| FR-AUTH-08 | [PROPOSED] Login throttling | Repeated failed logins from one username/IP are temporarily rejected (429) |

### FR-REQ — Requirement management

| ID | Requirement | Acceptance criteria |
|----|-------------|---------------------|
| FR-REQ-01 | Create/read/update requirements | Fields: key (unique, e.g. `REQ-001`), title, description, priority, status |
| FR-REQ-02 | List with filter and pagination | Filter by status/priority; `limit`/`offset` honoured |
| FR-REQ-03 | Link requirements to test cases | Many-to-many link; duplicate links rejected with 409 |
| FR-REQ-04 | Delete (Admin only) | Blocked with 409 if linked test cases exist unless links removed first [ASSUMPTION] |
| FR-REQ-05 | Coverage visibility | Each requirement shows linked test count and latest execution outcome |

### FR-TC — Test case management

| ID | Requirement | Acceptance criteria |
|----|-------------|---------------------|
| FR-TC-01 | CRUD test cases | Fields: key (`TC-001`), title, preconditions, steps, expected result, priority, status |
| FR-TC-02 | Link to ≥0 requirements | Orphan test cases allowed but flagged as "untraced" in metrics [ASSUMPTION] |
| FR-TC-03 | Filter/search | By status, priority, requirement, title substring |
| FR-TC-04 | Delete (Admin only) | Blocked with 409 if executions exist (history preserved); use status `Deprecated` instead |

### FR-EXE — Test execution tracking

| ID | Requirement | Acceptance criteria |
|----|-------------|---------------------|
| FR-EXE-01 | Record an execution of a test case | Fields: test case, result (`Pass`, `Fail`, `Blocked`, `Skipped`), executor (from session), timestamp, environment, build version, notes |
| FR-EXE-02 | Executions are immutable history | No update of result after creation; corrections are new executions [ASSUMPTION]. Admin may delete erroneous records |
| FR-EXE-03 | Filter executions | By test case, result, executor, date range |
| FR-EXE-04 | Traceability query | Given a requirement, return its test cases and their executions |

### FR-DEF — Defect management

| ID | Requirement | Acceptance criteria |
|----|-------------|---------------------|
| FR-DEF-01 | Create defect | Fields: key (`DEF-001`), title, description, severity, status, optionally linked to an execution |
| FR-DEF-02 | Lifecycle | Status `Open → In Progress → Resolved → Closed`, plus `Reopened`; invalid transitions return 422 |
| FR-DEF-03 | Assignment | Defect may be assigned to an active user |
| FR-DEF-04 | Traceability | Defect linked to an execution exposes its test case and requirements |
| FR-DEF-05 | Delete (Admin only) | — |

### FR-DASH — Dashboard and quality metrics

| ID | Requirement | Acceptance criteria |
|----|-------------|---------------------|
| FR-DASH-01 | Summary metrics | Totals: requirements, test cases, executions, open defects |
| FR-DASH-02 | Requirement coverage % | `requirements with ≥1 linked test case / total requirements` |
| FR-DASH-03 | Pass rate | Based on each test case's **latest** execution: `Pass / executed test cases` |
| FR-DASH-04 | Defects by severity and status | Counts grouped |
| FR-DASH-05 | Dashboard UI | React page rendering the metrics; handles empty state |
| FR-DASH-06 | [PROPOSED] Trend over time | Daily pass-rate series for last N days |

### FR-EXP — CSV report export

| ID | Requirement | Acceptance criteria |
|----|-------------|---------------------|
| FR-EXP-01 | Export requirements, test cases, executions, defects, traceability matrix as CSV | `text/csv`, UTF-8, header row, `Content-Disposition` attachment |
| FR-EXP-02 | CSV-injection protection | Cells beginning with `=`, `+`, `-`, `@` are prefixed with `'` |
| FR-EXP-03 | Authorised | Both roles may export; unauthenticated denied |

## 4. Non-functional requirements

| ID | Requirement |
|----|-------------|
| NFR-SEC-01 | All SQL uses parameterized queries (`?` placeholders); no string-formatted SQL |
| NFR-SEC-02 | `PRAGMA foreign_keys = ON` on every connection; FK constraints in schema |
| NFR-SEC-03 | Session tokens are random (≥256 bits); only a SHA-256 hash is stored |
| NFR-SEC-04 | Secrets only from environment; `.env` is gitignored |
| NFR-SEC-05 | CORS restricted to configured frontend origin |
| NFR-DATA-01 | Only synthetic data for seeds, fixtures and tests |
| NFR-TRC-01 | Requirement → test case → execution traceability enforced by schema |
| NFR-PERF-01 | [ASSUMPTION] Designed for a single-node, small-team load (≤ ~50 users, ≤ 10k records); list endpoints paginated |
| NFR-MNT-01 | Frontend, backend and automation code kept in separate folders |
| NFR-REP-01 | Setup and test commands reproducible and documented once code exists |

## 5. Assumptions

1. **[ASSUMPTION]** Bearer-token sessions stored server-side in SQLite (not JWT) to allow revocation.
2. **[ASSUMPTION]** Default session lifetime 8 hours, configurable by env var.
3. **[ASSUMPTION]** Self-registration is disabled; only Admin creates users.
4. **[ASSUMPTION]** Single project/workspace (no multi-tenancy).
5. **[ASSUMPTION]** Keys (`REQ-001`) are generated by the backend.
6. **[ASSUMPTION]** Issue #5 contents match the task brief.

## 6. Proposed features (not committed)

- **[PROPOSED]** Login throttling (FR-AUTH-08), trend metrics (FR-DASH-06).
- **[PROPOSED]** Audit log table of create/update/delete actions.
- **[PROPOSED]** Test suites/plans grouping test cases (mentioned in repo README as planned).
- **[PROPOSED]** Attachments on defects/executions.

## 7. Known limitations / risks

- SQLite supports a single writer; adequate for MVP only.
- Server-side sessions require a DB lookup per request.
- Argon2id parameters need tuning on target hardware.
- No email, SSO, or password-reset flow in MVP [ASSUMPTION]; Admin resets passwords.
