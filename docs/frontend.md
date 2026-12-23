# Frontend (React) — GitHub issue #7

Implements issue #7 "Implement React frontend" (milestone *TestPilot MVP*): dashboard, test management and defect management interfaces over the FastAPI backend described in `api-specification.md`.

**Status:** implemented, **not yet verified by an executed typecheck, build or test run** (see §7). The owner has run `npm install` (`package-lock.json` exists).

## 1. Prerequisites

- Node.js 18+ and npm.
- A running backend (`backend/`, see README) with a bootstrap Admin created via `python -m app.cli create-admin`.
- Backend `TESTPILOT_CORS_ORIGIN` equal to the frontend origin (default `http://localhost:5173`).

## 2. Setup and commands (run from `frontend/`)

```powershell
npm install
Copy-Item .env.example .env.local     # then edit VITE_API_BASE_URL if the API is not on 127.0.0.1:8000
npm run dev          # http://localhost:5173
npm run typecheck    # tsc --noEmit
npm test             # vitest run (React Testing Library, fetch stubbed in tests only)
npm run build        # typecheck + production build into dist/
```

| Variable | Purpose |
|----------|---------|
| `VITE_API_BASE_URL` | Backend base URL (no `/api/v1` suffix). **Required**: there is no hardcoded fallback; the app shows a configuration error if unset. |

No lint script exists: ESLint is not configured (would be a new dependency).

## 3. Architecture

| Path | Responsibility |
|------|----------------|
| `src/api/` | `client.ts` (fetch wrapper, error parsing, 401 handling, CSV download), `endpoints.ts` (one function per backend endpoint), `types.ts` (contract types). No presentation logic. |
| `src/auth/` | `sessionStorage.ts` (token storage), `AuthContext.tsx` (login/logout/session restore). |
| `src/lib/` | `validation.ts` (mirrors backend Pydantic limits), `hooks.ts` (hash router, `useAsync`), `format.ts`. |
| `src/components/` | Reusable named-export components: layout, form fields, feedback (loading/empty/error), pagination, execution form. |
| `src/pages/` | Login, Dashboard, Requirements, Test Cases, Executions, Defects, Reports, Users, Account. |

Routing is a small hash router (`#/requirements`) to avoid adding a routing dependency and server rewrite rules. Runtime dependencies: `react`, `react-dom` only.

## 4. Authentication and token storage (deliberate decision)

The backend issues an opaque bearer token (`POST /auth/login` → `access_token`, `expires_at`) and sends no cookies, so the SPA must hold the token.

- **Storage: `sessionStorage`** (key `testpilot.session`, holds token, `expires_at` and `{id, username, role}`). Chosen over `localStorage` (persists after the browser closes, shared across tabs) and over memory-only (every reload would force re-login; `architecture.md` §3 lists sessionStorage as the accepted fallback).
- **Residual risk:** script injected via XSS could read it. Mitigations: React escaping, no `dangerouslySetInnerHTML`, no third-party scripts, server-side revocation on logout/role change/password change, 8-hour server expiry (`TESTPILOT_SESSION_TTL_MINUTES`), expired entries discarded client-side. A strict Content-Security-Policy is recommended at deployment time ([PROPOSED]).
- Token is sent only in the `Authorization: Bearer` header, never in URLs (including CSV downloads).
- On startup a stored session is re-validated with `GET /auth/me` (refreshes role).
- **401** on an authenticated request (code other than `invalid_credentials`) clears the session and returns to the login page with an "expired" notice. `invalid_credentials` 401s (bad login, wrong current password) are shown inline and do **not** sign the user out.
- **403** shows "You do not have permission…" and keeps the session.
- Errors follow the backend format `{"error": {"code", "message", "details"}}`; 422 `details[].loc` last element maps to the form field.

## 5. Role-based UI (server remains the authority)

| Element | Admin | Tester |
|---------|:-----:|:------:|
| Dashboard, Requirements, Test Cases, Executions, Defects, Reports, Account | ✔ | ✔ |
| Users page / nav link, role change, activate/deactivate, revoke sessions, reset password | ✔ | hidden; direct URL shows a permission message and makes no request |
| Delete requirement / test case / execution / defect | ✔ | button hidden |

## 6. Feature to requirement mapping

| Area | Backend endpoints used | Requirement IDs |
|------|------------------------|-----------------|
| Login / logout / change password | `/auth/login`, `/auth/logout`, `/auth/me`, `/auth/change-password` | FR-AUTH |
| Dashboard | `/dashboard/summary` | FR-DASH-01..05 (empty state: null percentages shown as "N/A") |
| Requirements and traceability | `/requirements`, `/requirements/{id}/traceability`, `PUT/DELETE /requirements/{id}/test-cases/{tc}` | FR-REQ, NFR-TRC-01 |
| Test cases | `/test-cases` (create can link requirements) | FR-TC |
| Test execution | `POST /test-cases/{id}/executions`, `/executions` | FR-EXE-01..04 |
| Defects (lifecycle transitions, trace) | `/defects`, `/defects/{id}/transition` | FR-DEF-01..05 |
| Reports | `/exports/{requirements,test-cases,executions,defects,traceability}.csv` | FR-EXP-01..03 |
| User management | `/users`, `/users/{id}`, `/users/{id}/revoke-sessions`, `/users/{id}/reset-password` | FR-AUTH-04, FR-AUTH-07 |

Sub-IDs were checked against `requirements.md` (the earlier `FR-EXEC` label was a naming error; the ID is `FR-EXE`). Test titles carry the requirement IDs they cover.

## 7. Automated tests and verification

Vitest + React Testing Library (jsdom), `fetch` stubbed **only in tests** (`src/test/helpers.tsx`); all data is synthetic. Files:

- `src/api/client.test.ts` — bearer header, query building, error parsing (typed `rejection`/`assertApiError` helpers), 401/403, network errors, base-URL validation (https in production, loopback exception), filename whitelist, delayed object-URL revoke, download filename and content (read through `readBlobText`, because jsdom's `Blob` may lack `.text()`), storage expiry.
- `src/lib/validation.test.ts` — boundaries (title 200, text 5000, env/build 100, password 12–128, ids, filter IDs).
- `src/auth/auth.test.tsx` — login validation/success/failure, session expiry, logout (incl. failed revoke warning), session restore.
- `src/pages/navigation.test.tsx` — role-based nav, admin-only page guard, hidden delete actions, not-found.
- `src/pages/dashboard-requirements.test.tsx`, `src/pages/workflows.test.tsx` — loading/empty/error states, forms, traceability, execution recording, defect transitions, user creation, CSV export, password change.
- `src/pages/management.test.tsx` — delete (success, cancel, 409) for requirements/test cases/executions, edit flows, paging and the last-row pager fix, debounced search, unlink and focus, picker-limit warning, stale-panel and form reset, untraced flag, deprecated gating, defect trace/edit/clear, ID filters, admin user actions.

**Verification status: NOT RUN by the implementing agent.** `npm install` has since been run by the project owner (a `package-lock.json` and `node_modules` now exist), but typecheck, tests and build have not been confirmed. Commands to run: `npm run typecheck`, `npm test`, `npm run build`, `npm audit`. Playwright E2E (`automation/e2e/`) is not part of this change. Timing note: the debounce test relies on typing three characters in well under the 300 ms debounce window. Reports download tests capture the delayed revoke timer (no real 10 s timer is left pending).

## 8. Assumptions and limitations

- Hash routing; no deep-link detail routes (details open as panels).
- **Numeric IDs (M-3).** Testers cannot call `GET /users`, so executor and assignee are shown/entered as numeric IDs. The Users page (Admin) now shows each user's ID so an Admin can hand it to a Tester; the defect form says so. A proper assignee picker needs a backend endpoint readable by Testers.
- **Picker limit (M-2).** Dropdowns/checklists load at most 100 records (backend page-size cap). A visible notice appears when more exist; the link-a-test-case picker only lists the first 100 test cases overall.
- **Requirement coverage (FR-REQ-05).** The list shows the linked-test count (with "no coverage" for zero); the latest outcome and a coverage summary are shown in the detail panel. A list-level latest outcome would need either one extra request per row or a backend field.
- **Untraced (FR-TC-02).** The backend list rows carry no link count, so "Untraced" is shown in the test case detail panel only.
- Filters exposed: requirement (test cases), test case ID and executor ID (executions), execution ID and assignee ID (defects). CSV exports remain unfiltered although the backend supports filters.
- The execution date filter converts a date to `T00:00:00Z` / `T23:59:59Z` (UTC). No from/to order validation is done in the UI because the backend does not enforce one (`parse_ts` only validates ISO format; an inverted range simply returns no rows).
- Length rules mirror the backend: description/preconditions/notes are measured as typed (the backend does not strip them); title, steps, expected result, environment and build are trimmed first.
- The document title is set per route (`<Page> · TestPilot`).
- Cross-origin responses hide `Content-Disposition` unless the backend sets `Access-Control-Expose-Headers`; the client falls back to the known filename. Any server-provided name must match `^[A-Za-z0-9][A-Za-z0-9._-]{0,95}\.csv$` (case-insensitive) without `..`, otherwise the fallback is used.
- Accessibility is built in (labels, `aria-invalid`/`aria-describedby`, landmarks, skip link, focus styles, keyboard-operable controls) but has not been audited with a screen reader or axe. Route-change focus management is not implemented.
- Lint is not configured.

## 9. Security notes

- **FSR-01 — recommended response headers** (set at the host/reverse proxy serving `dist/`; the dev server does not send them):
  - `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self' <API origin>; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`
  - `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, and `Strict-Transport-Security` once TLS is in place.
  - The build emits no inline scripts; the CSP above has not been tested against a production build (UNVERIFIED).
- **FSR-02 — dependencies.** `package-lock.json` now exists (installed: vite 5.4.21, vitest 2.1.9, tinypool 1.1.1, esbuild 0.21.5) and should be committed. Use `npm ci` and `npm audit --audit-level=high` in CI.
- **FSR-03 — CSV.** Formula neutralisation is done by the server and covers common cases only. The Reports page tells users to open files in Protected View. Backend follow-up: the sanitiser prefixes `'` for `= + - @ \t \r` but not a leading `\n` or other whitespace; harden it.
- **FSR-04 — transport/config.** `VITE_API_BASE_URL` must be an `http(s)` URL without credentials, query string or fragment (otherwise a `config_error`); it is normalised to origin + path without trailing slashes. Production builds (`import.meta.env.PROD`) additionally reject non-`https` unless the host is loopback. All `VITE_*` values are embedded in the public bundle: never put secrets in them.
- **FSR-05 — logout.** If revoking the session on the server fails (other than an already-invalid 401), local state is still cleared and the login page warns that the session was not confirmed revoked.
- **FSR-06 — role gating is cosmetic.** Hiding Users/Delete only improves UX; the backend enforces RBAC on every request.
- **FSR-08 — filenames.** See the whitelist above.
- Token storage is `sessionStorage` (see §4); any XSS would expose it, which is why no `dangerouslySetInnerHTML` is used and a strict CSP is recommended.

## 10. Dependency audit and upgrade recommendation (UNVERIFIED by the implementing agent)

`npm install` and `npm audit` were run by the project owner (not by the agent); the installed set is vite 5.4.21, vitest 2.1.9, tinypool 1.1.1, esbuild 0.21.5. The owner's `npm audit` reported: `vitest <=4.1.10` (via `@vitest/mocker`, `tinypool` — critical), and `esbuild <=0.24.2` (via `vite <=6.4.5`, `vite-node`). npm's automatic fix (`--force`) proposes vitest 5.1.2 and vite 8.4.5 (breaking).

- **Risk.** All affected packages are dev-time tooling (dev server, test runner, bundler). They are not shipped in `dist/`. The esbuild advisory concerns the dev server answering cross-origin requests, so run `npm run dev` only on localhost and do not expose it to a network. Likewise never expose `vitest --ui` or `vitest --api` to a network (they open a server that can execute code). The vitest/tinypool issues matter when running tests on untrusted code.
- **Decision.** `package.json` was **not** changed by the agent; the fixed versions and their peer ranges could not be verified, and guessing versions risks an uninstallable manifest. The current set (Vite 5, Vitest 2, plugin-react 4, jsdom 25) is mutually compatible but sits below the advisory-fixed ranges.
- **Recommended path (owner to run, then verify):**
  1. Upgrade as one coherent set, not `--force` on single packages: `npm install -D vite@latest vitest@latest @vitejs/plugin-react@latest jsdom@latest`, then `npm audit`.
  2. Check peers with `npm ls vite vitest @vitejs/plugin-react` and read each major's release notes.
  3. Expected breaking-change areas (from general knowledge, unverified): newer Vite majors require a newer Node (Node 20.19+/22.12+ for the latest lines); `@vitejs/plugin-react` majors track Vite majors; Vitest majors may change defaults (e.g. `vi.restoreAllMocks`/spy behaviour, which `src/test/setup.ts` relies on, and the `environment`/`css` options); jsdom majors raise the minimum Node. `@testing-library/react` 16, `dom` 10, `jest-dom` 6 and `user-event` 14 are not expected to need changes.
  4. Re-run `npm run typecheck`, `npm test`, `npm run build`; fix `vite.config.ts` only if a config option is reported as removed.
  5. Commit the lockfile and add `npm audit --audit-level=high` to CI.

## 11. Backend follow-ups (not changed here)

- Harden CSV sanitisation for a leading newline/whitespace.
- Correct `docs/requirements.md` §2: Testers cannot read users (`/users` is Admin-only).
- Expose `Content-Disposition` via CORS `expose_headers`.
- Provide a Tester-readable user lookup (assignee picker) and a latest-outcome field on requirement/test case list rows.
