# TestPilot MVP — Architecture

- **Source:** GitHub Issue #5
- **Status:** Design only. No application code exists yet; everything is *planned*.
- Tags: **[ASSUMPTION]**, **[PROPOSED]** (see [requirements.md](requirements.md)).

## 1. Overview

A three-part system with strictly separated code areas:

| Folder | Responsibility | Tech |
|--------|----------------|------|
| `frontend/` | Single-page dashboard UI | React + Vite |
| `backend/` | REST API, business rules, persistence | FastAPI, `sqlite3`, `argon2-cffi` [ASSUMPTION: library choice] |
| `automation/` | API and browser tests | Pytest, Playwright |

Docker and paid AI APIs are excluded for now.

```mermaid
flowchart LR
    U[User browser] --> F[React + Vite SPA]
    F -- HTTPS JSON, Bearer token --> A[FastAPI app]
    A --> S[Service layer]
    S --> R[Repository layer - parameterized SQL]
    R --> D[(SQLite file)]
    PW[Playwright E2E] --> F
    PT[Pytest API tests] --> A
```

## 2. Backend layering (planned)

```
backend/
  app/
    main.py            # app factory, CORS, router registration
    config.py          # env-based settings
    db.py              # connection helper (PRAGMA foreign_keys=ON), schema init
    security.py        # Argon2id hashing, token generation/hash
    deps.py            # get_current_user, require_role
    routers/           # auth, users, requirements, test_cases, executions, defects, dashboard, exports
    services/          # business rules (transitions, coverage metrics)
    repositories/      # SQL only, parameterized
    schemas/           # Pydantic request/response models
  schema.sql
  tests/               # backend unit tests
```

Rules: routers do no SQL; repositories take only bound parameters; dynamic sort/filter columns come from an allow-list, never from user input directly.

## 3. Frontend structure (implemented, issue #7; see `docs/frontend.md`)

Pages: Login, Dashboard, Requirements, Test Cases, Executions, Defects, Reports, Users (Admin only), Account. Token is kept in `sessionStorage` (decision recorded in `docs/frontend.md` §4; memory-only was rejected because reloads would force re-login); an API client attaches `Authorization: Bearer`; 401 (other than `invalid_credentials`) redirects to login; UI hides Admin-only actions but the server remains the authority. Hash routing; runtime dependencies are `react` and `react-dom` only.

## 4. Authentication and sessions

1. `POST /api/v1/auth/login` verifies the password via Argon2id (`verify`, constant-time). Run a dummy verification for unknown users to equalise timing.
2. Server generates a token with `secrets.token_urlsafe(32)`, stores **SHA-256(token)** in `auth_sessions` with `expires_at`; the raw token is returned once.
3. Every request: hash incoming token, look up row where `revoked_at IS NULL AND expires_at > now` and the user `is_active = 1`.
4. Logout sets `revoked_at`. Deactivating a user or changing their role/password revokes their sessions.
5. Expired sessions are purged opportunistically on login [ASSUMPTION].
6. Argon2id parameters come from config with library defaults as baseline; rehash on login if parameters change.
7. Bootstrap Admin: CLI/seed command reads `TESTPILOT_ADMIN_USERNAME` / `TESTPILOT_ADMIN_PASSWORD` from the environment; refuses to run if unset. No default credentials.

### Configuration (`.env.example`, placeholders only)

| Variable | Purpose |
|----------|---------|
| `TESTPILOT_DB_PATH` | SQLite file path |
| `TESTPILOT_SESSION_TTL_MINUTES` | Session lifetime (default 480) |
| `TESTPILOT_CORS_ORIGIN` | Allowed frontend origin |
| `TESTPILOT_ADMIN_USERNAME`, `TESTPILOT_ADMIN_PASSWORD` | Bootstrap admin, supplied at setup time |

## 5. Traceability model

```
Requirement ──(M:N requirement_test_cases)── TestCase ──(1:N)── Execution ──(0..N:1)── Defect
```

- Traceability query: join `requirements → requirement_test_cases → test_cases → test_executions` (and optionally `defects`).
- Foreign keys use `ON DELETE RESTRICT` on history-bearing parents so traceability cannot silently vanish.

## 6. RBAC permission matrix

Enforced server-side by a `require_role` dependency. ✔ allowed, ✖ denied (403).

| Resource / action | Admin | Tester |
|-------------------|:-----:|:------:|
| Login / logout / view own profile | ✔ | ✔ |
| Change own password | ✔ | ✔ |
| List/create/update/deactivate users, change roles | ✔ | ✖ |
| Revoke other users' sessions | ✔ | ✖ |
| Requirements: read / create / update | ✔ | ✔ |
| Requirements: delete | ✔ | ✖ |
| Link/unlink requirement ↔ test case | ✔ | ✔ |
| Test cases: read / create / update | ✔ | ✔ |
| Test cases: delete | ✔ | ✖ |
| Executions: read / create | ✔ | ✔ |
| Executions: delete | ✔ | ✖ |
| Defects: read / create / update / transition | ✔ | ✔ |
| Defects: delete | ✔ | ✖ |
| Dashboard metrics | ✔ | ✔ |
| CSV export | ✔ | ✔ |

[ASSUMPTION] Testers may edit records created by others (small trusted team).

## 7. Cross-cutting concerns

- **Errors:** uniform JSON `{ "error": { "code", "message", "details" } }` (see API spec).
- **Validation:** Pydantic models; max lengths; enumerations match DB `CHECK` constraints.
- **Timestamps:** UTC ISO-8601 text.
- **Logging:** never log passwords or tokens.
- **CSV:** streamed response with formula-injection neutralisation.
- **Concurrency:** SQLite WAL mode [ASSUMPTION]; short-lived connection per request.

## 8. Delivery phases (proposed)

1. Backend foundation: schema, auth, RBAC.
2. Requirements, test cases, links.
3. Executions, defects.
4. Dashboard metrics, CSV export.
5. React UI.
6. Pytest + Playwright suites.
7. CI/CD, then Docker (deferred).

## 9. Limitations

SQLite single-writer; no SSO; no multi-tenancy; token storage in the browser carries XSS exposure (mitigated by React escaping, strict CSP [PROPOSED]).
