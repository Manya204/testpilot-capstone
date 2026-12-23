# Test Execution Results

Date of execution: **2026-12-22**. All results below are real outputs of the commands listed, run once on the
working tree after the Developer's changes (login throttling, CLI validation, last-Admin transaction, Blob test fix).
Nothing was committed. Only synthetic data was used.

Related documents: [requirements.md](requirements.md), [test-strategy.md](test-strategy.md),
[security-review.md](security-review.md), [frontend.md](frontend.md), [frontend-qa-review.md](frontend-qa-review.md).
No GitHub issue numbers were available to the QE agent for this run; the frontend work is tracked as issue #7 in the README.

## 1. Environment

| Item | Value |
| --- | --- |
| OS | Windows 11 Enterprise |
| Python | 3.14.0 (repo `.venv`), pytest 9.2.0, pytest-playwright 0.10.0, Playwright 1.66.1, httpx 0.29.0 |
| Node / npm | v24.14.0 / 11.9.0 |
| Frontend tooling | vitest ^2.1.4, vite ^5.4.10, jsdom ^25.0.1, TypeScript ^5.6.3 |
| Browser | Chromium (installed by Playwright) |
| E2E stack | Isolated: temp SQLite DB, free backend port (prefers 8100), free Vite port (prefers 5273); the developer's running instances on 8000/5173 were not used |

## 2. Prerequisites and install

Run from the repository root (PowerShell). Installing dependencies needs approval in this project.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
pip install -r automation\requirements.txt
python -m playwright install chromium
cd frontend; npm install; cd ..
```

Environment variables for the app are documented in `backend/.env.example`. The E2E suite generates its own
random credentials per run; it needs no credentials from you and never prints or stores them.

## 3. Commands and results

| # | Command (working directory) | Result |
| --- | --- | --- |
| 1 | `..\.venv\Scripts\python -m pytest -q` (`backend\`) | **312 passed**, 0 failed, 9 subtests passed, 1 warning (starlette `httpx` deprecation), 95.9 s |
| 2 | `npx tsc --noEmit` (`frontend\`) | Exit code 0, no type errors |
| 3 | `npm test` (`frontend\`) | **131 passed** in 7 files, 0 failed, 10.4 s |
| 4 | `npm run build` (`frontend\`) | Exit code 0; 54 modules; `dist/` output (JS 196.07 kB, gzip 58.92 kB). `dist/` is gitignored |
| 5 | `npm audit` (`frontend\`) | Exit code 1: **8 vulnerabilities (3 moderate, 2 high, 3 critical)** |
| 6 | `npm audit --omit=dev` (`frontend\`) | Exit code 0: **found 0 vulnerabilities** |
| 7 | `..\..\.venv\Scripts\python -m pytest --junitxml=..\..\evidence\e2e\junit.xml` (`automation\e2e\`) | **26 passed**, 0 failed, 1 warning (pytest-playwright `base_url` fixture deprecation), 46.6 s |

### npm audit summary (development dependencies only)

All 8 findings are in dev tooling. Production dependencies have none.

| Package | Severity | Direct? |
| --- | --- | --- |
| vitest | critical | yes |
| vite | critical | yes |
| tinypool | critical (prototype pollution leading to RCE in worker options) | no (via vitest) |
| jsdom | high | yes |
| parse5 | high (denial of service) | no (via jsdom) |
| esbuild | moderate (dev server accepts cross-origin requests) | no (via vite) |
| vite-node | moderate | no |
| @vitest/mocker | moderate | no |

`npm audit fix --force` would apply breaking major upgrades (vite 8, vitest 5, jsdom 29). It was **not** run and
needs approval and regression testing. The vulnerable code runs only on developer machines (dev server and test
runner), not in the production bundle. Do not expose the Vite dev server to untrusted networks or browse untrusted
sites while it runs.

## 4. Re-run commands

```powershell
# Backend
cd backend
..\.venv\Scripts\python -m pytest -q

# Frontend
cd ..\frontend
npx tsc --noEmit
npm test
npm run build
npm audit
npm audit --omit=dev

# Browser E2E (starts and stops its own isolated backend and frontend)
cd ..\automation\e2e
New-Item -ItemType Directory -Force ..\..\evidence\e2e | Out-Null
..\..\.venv\Scripts\python -m pytest --junitxml=..\..\evidence\e2e\junit.xml
```

Optional E2E overrides: `TESTPILOT_E2E_BACKEND_PORT`, `TESTPILOT_E2E_FRONTEND_PORT`, and
`TESTPILOT_E2E_EXTRA_ENV="NAME=value;NAME2=value"` (extra backend environment settings). The suite sets
`TESTPILOT_LOGIN_IP_MAX_FAILURES=1000` so per-IP throttling cannot lock out the run; per-username throttling is left
at its configured default and is what the throttle test exercises.

`pytest-output.txt` was produced by piping the same command through `Tee-Object`.

## 5. Browser E2E coverage (`automation/e2e/`)

Tests use accessible locators, arrange-act-assert structure, one API login per user per session, and disposable
synthetic users. Passwords are random per run and are masked in all screenshots.

| Requirement | E2E test(s) | Result |
| --- | --- | --- |
| FR-AUTH-01 (login, generic 401) | `test_auth.py`: valid login (Admin, Tester); wrong password; unknown user message equals wrong-password message; empty form blocked | Passed |
| FR-AUTH-04 (logout revokes) | `test_auth.py::test_logout_clears_session_and_revokes_token` | Passed |
| FR-AUTH-05 (RBAC) | `test_rbac.py`: Tester has no Users link; direct navigation to `#/users` blocked with no API call; admin endpoints return 403 (list, create, get, patch role, revoke, reset password, delete requirement); unauthenticated 401; no self-escalation | Passed |
| FR-AUTH-07 (Admin manages users) | `test_rbac.py`: Admin creates a Tester in the UI and that Tester signs in; short password rejected | Passed |
| FR-AUTH-08 (throttling, [PROPOSED]) | `test_throttle.py`: repeated failures return 429 with `Retry-After`; correct password rejected while locked; UI shows the message; other users unaffected | Passed |
| FR-REQ-01 | `test_workflow.py`: create requirement in UI; empty title rejected | Passed |
| FR-TC-01, FR-TC-02 | `test_workflow.py`: create test case linked to a requirement; traceability confirmed through the API | Passed |
| FR-EXE-01, FR-EXE-03 | `test_workflow.py`: record a Fail execution in the UI; appears in history and in the filtered Executions list | Passed |
| FR-DEF-01, FR-DEF-02, FR-DEF-04 | `test_workflow.py`: create defect linked to an execution; Open, In Progress, Resolved; no invalid "Closed" action from Open; trace shown | Passed |
| FR-DASH-01, FR-DASH-05 | `test_workflow.py`: dashboard totals equal the API summary | Passed |
| FR-EXP-01, FR-EXP-02 | `test_workflow.py`: five CSV downloads with expected file names and seeded data; formula-like title neutralised | Passed |

## 6. Other requirement mapping (unit/API/static suites)

Executed in this run, file names only. Per-test mapping to requirement IDs is not maintained for the backend suite.

| Requirement area | Suite |
| --- | --- |
| FR-AUTH, FR-AUTH-08 | `backend/tests/test_auth.py`, `test_login_throttle.py`, `test_users_rbac.py`, `test_rbac_matrix.py`, `test_admin_guard_and_cli.py`, `test_cli_and_schema.py` |
| FR-REQ, FR-TC, FR-EXE | `test_requirements_test_cases.py`, `test_validation_boundaries.py` |
| FR-DEF | `test_defects.py` |
| FR-DASH, FR-EXP | `test_dashboard_exports.py` |
| NFR-SEC-05 | `test_cors_and_registration.py` |
| Frontend UI (FR-AUTH, FR-REQ, FR-TC, FR-EXE, FR-DEF, FR-DASH, FR-EXP) | `frontend/src/**/*.test.ts(x)` (describe blocks carry requirement IDs) |

## 7. Evidence files

- `evidence/e2e/junit.xml`: JUnit XML for the 26 E2E tests.
- `evidence/e2e/pytest-output.txt`: console output of the E2E run.
- `evidence/e2e/screenshots/`: 18 PNGs: `auth-01` to `auth-05` (login page, dashboards, invalid credentials, logout, throttled), `rbac-01` to `rbac-05` (new-user form, users list, new Tester dashboard, Tester navigation, blocked Users page), `wf-01` to `wf-06` (dashboard, requirement, test case, execution, defect open and resolved).
- Backend, frontend and audit console outputs were reviewed in the terminal and are summarised in section 3; they were not saved as files.

Sanitisation: password inputs are masked black in every screenshot (confirmed by viewing the three that show a form with
a password field or a login error: `rbac-01`, `auth-03`, `auth-05`). Text evidence was scanned for `access_token`,
`bearer`, `secret`, `password=`, `token=`, `authorization` and long random-looking strings; there were no matches other
than a pytest warning class name. Bearer tokens are injected into the browser in memory only and never written out.
Usernames visible in screenshots are synthetic (`qa_*`).

## 8. Defects

No application defects were found in this run.

## 9. Known gaps and limitations

- E2E does not yet cover: password reset or change password from the UI, deactivate and revoke from the UI,
  session expiry notice, requirement or test case edit, delete and link/unlink flows, pagination and filters,
  Tester-only hiding of Delete buttons, keyboard and accessibility checks, or browsers other than Chromium.
- Some E2E prerequisites are seeded through the API, so those UI steps are not exercised end to end.
- The throttle test does not wait for lockout expiry (no fixed sleeps), so unlock-after-timeout is not covered in the
  browser; the backend suite covers throttle behaviour at API level.
- Throttle state is in-memory and per process (see `security-review.md`).
- Backend and frontend console outputs were not saved as evidence files.
- CI/CD is not set up, so these commands run only locally.
- `npm audit` dev-dependency findings are unresolved pending an approved upgrade.
- Individual backend test names are not tagged with requirement IDs.
