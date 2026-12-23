# Frontend QA Review (static, independent)

- **Scope:** React frontend in `frontend/` for GitHub issue #7 (dashboard, test management, defect management, plus auth, requirements/traceability, executions, reports/CSV, users/RBAC).
- **Related:** issue #5 (architecture, requirements, API contract). Docs: [requirements](requirements.md), [api-specification](api-specification.md), [test-strategy](test-strategy.md), [frontend](frontend.md).
- **Reviewer role:** QE, independent of the developer-generated code.

## 0. Execution status: NOTHING WAS EXECUTED

This review is **static inspection only**.

- No shell command was run. There was no `npm install`, `npm run typecheck`, `npm test`, `npm run build`, or backend start.
- No frontend or backend test was run, so there are **zero executed pass or fail counts**.
- Every statement of the form "this test would pass/fail" or "this compiles" is a **reading-based prediction**, not evidence.
- No `package-lock.json` exists, and no `evidence/` artifacts were produced.
- No production code, tests or data were modified. This file is the only change.
- Test data referenced is synthetic (see `frontend/src/test/helpers.tsx`). The TestPilot MCP tools were not used (not part of this task).

Files reviewed:

- Frontend: all of `frontend/src/**` (components, pages, API layer, auth, lib, tests), `package.json`, `tsconfig.json`, `vite.config.ts`, `index.html`, `.env.example`.
- Backend: `backend/app/{main,deps,errors,config}.py`, all routers, `schemas/__init__.py`, and the services/repositories for defects, executions, users, auth, requirements, test cases and dashboard.
- Docs: `docs/requirements.md`, `api-specification.md`, `test-strategy.md`, `frontend.md`, `architecture.md` (RBAC), `README.md` (frontend status).
- Instructions: `.github/instructions/frontend.instructions.md`, `testing.instructions.md`.

## 1. Requirements analyzed

| Area | Source | Notes |
|------|--------|-------|
| FR-AUTH-01/03/04/05/07 | requirements.md §3 | Login, expiry, revocation, RBAC, user admin |
| FR-REQ-01..05 | requirements.md | CRUD, filter/page, link, delete (Admin), coverage visibility |
| FR-TC-01..04 | requirements.md | CRUD, link, filter, delete (Admin) |
| FR-EXE-01..04 | requirements.md | Record, immutable, filter, traceability |
| FR-DEF-01..05 | requirements.md | Create, lifecycle, assignment, trace, delete (Admin) |
| FR-DASH-01..05 | requirements.md | Metrics and UI with empty state |
| FR-EXP-01..03 | requirements.md | Five CSVs, injection protection (server), authorised |
| NFR-SEC-04/05, NFR-MNT-01 | requirements.md | No secrets or hardcoded URL, CORS, separation |
| Frontend standards | frontend.instructions.md | Loading/empty/error, validation, a11y, keyboard, API separation, no hardcoded URL, tests |
| Test standards | testing.instructions.md | AAA, positive/negative/boundary, requirement links, stable locators, no fixed waits |

## 2. Contract comparison (frontend vs ACTUAL backend)

Result: **no endpoint, method, payload-field, enum or role mismatch was found** against the implemented backend. Nearly all items below were checked against router and schema code, not only the docs.

| Check | Verdict |
|-------|---------|
| Base path `/api/v1` and `Authorization: Bearer` (`client.ts`) | Matches `main.py` (`prefix="/api/v1"`) and `deps.py` |
| Error envelope `{error:{code,message,details[{loc,message,type}]}}` (`client.ts` `toApiError`) | Matches `errors.py` |
| 401 handling: `invalid_credentials` is not session expiry | Matches `services/auth.py` (login and change-password use `invalid_credentials`, bad token uses `unauthorized`) |
| Paging `limit` ≤ 100, `offset` ≥ 0; `PAGE_SIZE = 25` and the 100 list calls | Within `deps.pagination` bounds |
| Enums (priority, statuses, result, role) in `types.ts` | Identical to `schemas/__init__.py` |
| `DEFECT_TRANSITIONS` | Identical to `services/defects.ALLOWED_TRANSITIONS` |
| Requirements CRUD, `PUT/DELETE /requirements/{id}/test-cases/{tc}` (link returns requirement detail, unlink returns 204), `/traceability` | Match |
| Test case create with `requirement_ids`, PATCH without it, `POST /test-cases/{id}/executions` | Match (`extra="forbid"`, so no stray fields are sent) |
| Execution filters `from`/`to` (UTC `…T00:00:00Z`/`…T23:59:59Z`); stored timestamps have second precision (`db.format_ts`) | Match; the inclusive end bound is correct |
| Defect create/PATCH/transition payloads; PATCH sends `execution_id`/`assigned_to` as `null` to clear | Match `DefectUpdate` and `services/defects.update` |
| Users: create body, PATCH `{role}`/`{is_active}`, `revoke-sessions`, `reset-password {new_password}` | Match |
| Admin-only: `DELETE` on requirement, test case, execution, defect; all `/users*` | UI hides or guards exactly these (`isAdmin`, `UsersPage`) |
| Dashboard keys (`latest_results.NotRun`, null percentages) | Match `services/dashboard.py` |
| Export file names and `Content-Disposition` | Match. The CORS middleware has no `expose_headers`, so the browser cannot read the header cross-origin and the filename fallback is used. The identical name is used, and `frontend.md` §8 documents this |
| Client-side limits vs `schemas`: title 1–200 (stripped), text 5000, environment/build 100, steps/expected required, username 3–50 + pattern, email pattern/254, password 12–128, `q` ≤ 100, ids ≥ 1 | Match (see F-9 for one whitespace nuance) |

Documentation inconsistency (not a frontend defect):

- `requirements.md` §2 says a Tester is "read-only on users".
- `architecture.md` §6 and the backend (`routers/users.py`, router-level `require_role("Admin")`) make `/users` Admin-only.
- The frontend follows the backend. The requirement text should be corrected.

## 3. Findings (severity-ranked)

Severity reflects impact if the finding is confirmed. No Critical defect was identified by static review. Items that depend on tooling behaviour are marked **Unverified**.

### High

**H-1. Build, typecheck and tests are entirely unverified, and the dependency tree is not reproducible.**
- `npm run build` is `tsc --noEmit && vite build`, and `tsconfig.json` includes `src`, so a type error in any `*.test.ts(x)` also fails the production build.
- There is no `package-lock.json`, and all versions use `^` ranges, so a future install may resolve differently from what the author intended.
- Evidence: `package.json`, `tsconfig.json` (`include: ["src", …]`), `docs/frontend.md` §7 ("NOT RUN").
- Action: run install, typecheck, test and build, commit the lockfile, and record real results under `evidence/`. The Definition of Done in `AGENTS.md` and `test-strategy.md` §8 is not met until then.

### Medium

**M-1. Pagination dead end after deleting the last row of the last page.**
- `Pagination.tsx:13` returns `null` when `total <= limit`.
- Scenario: 26 records, user is on page 2 (`offset = 25`) and deletes the only item. `total` becomes 25, so the pager disappears, while `offset` stays 25 and the API returns `items: []`.
- The user sees "No … found" with no controls until a filter changes.
- Affects the Requirements, Test Cases, Defects and Executions pages (all have delete and `offset` state).
- Likely fix: when `items` is empty and `offset > 0`, step `offset` back. This is not covered by any test.

**M-2. Dropdowns and checkboxes are silently truncated to 100 records.**
- `RequirementsPage.tsx:76` (link-a-test-case picker), `TestCasesPage.tsx:27` (requirement checkboxes) and `ExecutionsPage.tsx:51` (executable test cases) all use `limit: 100` with no "more available" indicator.
- With more than 100 items, records cannot be linked or executed from the UI.
- Partially documented in `frontend.md` §8, but there is no user-visible warning, search or paging.
- Also, the picker lists only the first 100 test cases overall, then filters out the linked ones. A requirement with many linked cases can show a nearly empty picker even though unlinked cases exist beyond page 1.

**M-3. Defect execution and assignee are raw numeric IDs, and Testers cannot discover valid IDs.**
- `DefectsPage.tsx:55-56` uses free-text "Execution ID" and "Assignee user ID".
- `GET /users` is Admin-only, so a Tester has no way to find an assignee ID. The execution ID has to be copied from the Executions page.
- Supports FR-DEF-01/03 only minimally. This is a usability and traceability risk (the wrong ID is accepted if it exists).
- Possible approaches: an execution picker (`/executions`), and an assignee source the backend allows Testers to read (this needs a backend or API decision, so it is not a frontend-only fix).

**M-4. Several documented filters and requirement features are not exposed.**
- `GET /executions` `test_case_id` and `executed_by` (FR-EXE-03).
- `GET /test-cases` `requirement_id` (FR-TC-03).
- `GET /defects` `assigned_to` and `execution_id`.
- CSV exports are always unfiltered, although the API spec §9 says they accept the same filters.
- FR-REQ-05 asks for "linked test count and latest execution outcome" per requirement. The list shows only the count; the latest outcome is visible only in the detail panel.
- FR-TC-02 ("untraced" flag) is not shown on test cases.
- Backend `GET /test-cases` list rows carry no link count, so this needs the API or an extra call.
- Partly acknowledged in `frontend.md` §8 (exports), but the other gaps are not listed there.

**M-5. Tests do not cite requirement IDs, and the frontend uses an ID that does not exist.**
- `testing.instructions.md` requires linking tests to requirements. A grep of the test files finds no `FR-` or `NFR-` references.
- `TestCasesPage.tsx:161` and `ExecutionsPage.tsx:79` cite **`FR-EXEC`**, but `requirements.md` uses **`FR-EXE`**. `docs/frontend.md` §6 repeats `FR-EXEC` and admits that sub-IDs are unconfirmed.
- `test-strategy.md` §4 (traceability table) has no row for the frontend Vitest tests. The component level is listed in §2 only.
- See the matrix in §6 of this document for the reconstructed mapping.

**M-6. Significant test coverage gaps (see §5).** Many user-facing flows and all failure paths for delete, edit, link/unlink and user administration have no test.

**M-7. Stale detail panel and form state when switching records (Unverified in the browser).**
- `TestCaseDetail` (`TestCasesPage.tsx:94`) and `DefectDetail` (`DefectsPage.tsx:89`) use `loading && !data`. When another row's View is clicked, the old record stays visible while the new one loads.
- `ExecutionForm` has no `key`, so typed Result/Environment/Notes persist when `testCaseId` changes.
- In `ExecutionsPage.tsx:72`, `{tcId && <ExecutionForm …/>}` has the same issue when a different test case is selected.
- Risk: a result or notes typed for one test case is submitted against another. Adding `key={tc.id}` or resetting state would remove the risk.

### Low

- **L-1. `RequirementDetail` and `ExecutionDetail` replace the whole panel with "Loading…"** (`RequirementsPage.tsx:93`, `ExecutionsPage.tsx:15`) on every reload. After "Link" or "Unlink" the focused button disappears and keyboard focus is lost. The other two detail panels use `loading && !data`, so behaviour is inconsistent.
- **L-2. `saveBlob` revokes the object URL synchronously after `click()`** (`client.ts:139`). Some browsers (notably Firefox and Safari) may cancel the download. A short deferred revoke is the usual practice. Unverified; jsdom tests cannot detect this.
- **L-3. Search fires one request per keystroke** (no debounce) on Requirements and Test Cases (`RequirementsPage.tsx:235`, `TestCasesPage.tsx:212`). Stale responses are discarded (`active` flag in `useAsync`), so it is a load and flicker concern, not a correctness bug.
- **L-4. `maxLen` trims before measuring** (`validation.ts:21`). Backend `LongText` (description, notes, preconditions) is **not** stripped, so a value of exactly 5000 characters plus trailing whitespace passes client validation and fails with a server 422. The server error is still shown, so this is cosmetic.
- **L-5. Admin "Reset password" form has no `saving` state** (`UsersPage.tsx:73`), so a double submit is possible. The other forms disable the button while saving.
- **L-6. Date filters have no from ≤ to check** (`ExecutionsPage.tsx:135-136`). An inverted range just returns an empty list.
- **L-7. Accessibility gaps (static review only, never audited with axe or a screen reader).**
  - Route changes do not move focus to `<main tabIndex={-1}>` (`Layout.tsx:36`) and do not update `document.title`.
  - Opening a form or detail panel above the list does not move focus into it.
  - `Notice` and `Loading` both use `role="status"`, so several status regions can exist at once. This is also why tests must be careful with `getByRole("status")`.
  - Form-level errors are `role="alert"`, which is good, but the invalid field is not focused after a failed submit.
- **L-8. Users page** cannot edit email (the API allows it), and self-"Revoke sessions" is allowed, which logs the Admin out on the next request via the 401 path. Acceptable, but worth a confirmation prompt.
- **L-9. Delete buttons are shown for requirements with linked test cases** (the backend will return 409). The error text is shown correctly, but the button could be disabled or explained upfront.
- **L-10. CORS origin coupling.** The backend allows exactly one origin (`http://localhost:5173`). Opening the app at `http://127.0.0.1:5173` (while the API URL uses `127.0.0.1:8000`) fails with an opaque network error that the UI reports as "Unable to reach the server". This is documented in `frontend.md` §1, but the login error does not hint at it.
- **L-11. Documentation drift outside the frontend.** `api-specification.md` and `requirements.md` still say "no endpoints are implemented / design only", while the README says the backend is implemented. This is not a frontend defect, but it makes traceability reading confusing.

### Positives (for balance)

- No hardcoded backend URL or credential (`getApiBaseUrl` fails clearly when `VITE_API_BASE_URL` is unset; `.env.example` has placeholders only).
- The token is in a header only, never in a URL or in the CSV download links.
- API code (`src/api/`) is separate from the pages, and reusable components use named exports.
- All list pages have loading, empty and error states with Retry.
- Inputs have labels, `aria-invalid` and `aria-describedby`.
- There is a skip link and semantic table headers.
- There are no `dangerouslySetInnerHTML` uses (grep-level check was not run; none seen during reading).

## 4. Likely compile and type issues

No definite compile error was found by reading. Unverified risks that the first `npm run typecheck` should confirm:

| # | Location | Concern | Likelihood |
|---|----------|---------|-----------|
| T-1 | `workflows.test.tsx:219` | `mockImplementation(function (this: HTMLAnchorElement) {…})` against Vitest's mock type that declares no `this`; may be accepted or may raise a signature error | Low–Medium |
| T-2 | `App.tsx` `Record<string, () => JSX.Element>` | Relies on the global `JSX` namespace from `@types/react` 18.3; fine for `^18.3.12` | Low |
| T-3 | `tsconfig.json` `types: ["vite/client","vitest/globals"]` | Needs both packages installed; test files use globals (`describe`, `vi`, `afterEach`) without importing them in some files | Low |
| T-4 | `noUnusedLocals` / `noUnusedParameters` | Imports in every file appeared to be used on reading; any miss would be a build error | Low |
| T-5 | Test handlers that sometimes `return` nothing | Allowed because `noImplicitReturns` is not enabled and `FakeHandler` allows `undefined` | Low |

Runtime or env notes:

- `useAsync` intentionally calls `useCallback(loader, deps)`. There is no ESLint config, so a stale-closure mistake in a future caller would not be caught (`frontend.md` already notes that lint is absent).
- Vite 5, Vitest 2 and jsdom 25 require Node 18+; `frontend.md` states Node 18+.

## 5. Test quality and gap analysis (static)

Test files: `api/client.test.ts`, `auth/auth.test.tsx`, `lib/validation.test.ts`, `pages/dashboard-requirements.test.tsx`, `pages/navigation.test.tsx`, `pages/workflows.test.tsx`; helpers in `src/test/`.

### 5.1 Selector and mock review (could any test break for the wrong reason?)

I walked the tests against the component DOM and found **no clearly broken selector or mock**. Points checked:

- Label queries: `Fields.tsx` renders `Label *` with an `aria-hidden` star. `getByLabelText("New password *")` (exact string) and the regex queries match the label text content as expected. Exact-name queries such as `"Link"` do not collide with `"Unlink TC-003"` (full-string match).
- `section aria-label=…` gives `role="region"`, which the tests use.
- `stubApi` auto-answers `/auth/me`, so the startup re-validation does not hit "Unhandled fake request".
- The first Dashboard test calls `getByRole("status")` synchronously. At that moment only the "Restoring session…" status exists. Confirm this when run, because `Notice` and `Loading` share the role (see L-7).
- `workflows.test.tsx` stubs `window.confirm`, `URL.createObjectURL` and `HTMLAnchorElement.prototype.click`. jsdom does not implement the URL functions, and the tests restore the originals.
- `setup.ts` stubs `VITE_API_BASE_URL` and restores globals, storage and hash after each test. This keeps tests isolated, with no fixed waits (they use `findBy*` and `waitFor`).
- Unhandled fake requests throw inside `fetch`, which the client turns into a "network error". A missing stub therefore surfaces as a UI error or a timeout, not as a clear message.

Quality issues in the tests:

1. `auth.test.tsx:45` puts `expect(…)` **inside the fetch handler**. If it fails, the throw is swallowed by the client as a network error and the test fails later with a timeout. Capture the request and assert afterwards (as `workflows.test.tsx` does with `posted`).
2. `client.test.ts` "does not send Authorization when auth is disabled" uses `/auth/logout` with `auth:false`. The real logout call sends the token, so the example is misleading. Use `/auth/login`.
3. `navigation.test.tsx:27` is titled "marks the current page and shows a permission message…" but never asserts `aria-current` for that case. The `aria-current` check lives in a different test.
4. `navigation.test.tsx` first test is titled "shows the Users link **and admin actions**" but checks navigation links only.
5. Several assertions are weak. `findAllByText(...).length > 0` (422 inline error) and `getAllByText("N/A")` do not verify which field or metric shows the value.
6. The tests have no requirement-ID tags (M-5), and several tests use multiple unrelated assertions in one test (Account, Users).
7. Positive, negative and boundary cases exist for validation (200/201, 100/101, 11/12/129, 5000/5001), which is good. There are no boundary tests for paging (limit/offset edges).

### 5.2 Coverage gaps

| Gap | Related requirement | Priority |
|-----|---------------------|----------|
| Delete flows for requirement, test case, execution (success, 409 conflict message, cancel on confirm) | FR-REQ-04, FR-TC-04, FR-EXE-02, FR-DEF-05 | High |
| Edit flows (`PATCH`) for requirement, test case, defect; payload contents | FR-REQ-01, FR-TC-01, FR-DEF-01 | High |
| Test case create **with `requirement_ids`** (checkbox → payload) | FR-TC-02, NFR-TRC-01 | High |
| Unlink (`DELETE`) and link idempotency; link error path | FR-REQ-03 | Medium |
| Pagination (next/prev, `offset` in URL, page reset on filter change, the M-1 dead end) | FR-REQ-02 | Medium |
| Admin user actions: role change, deactivate/activate, revoke sessions, reset password (success and error); self-protection (disabled controls) | FR-AUTH-04/07 | High |
| Last active Admin 422 message display | FR-AUTH-07 | Medium |
| Defect detail trace rendering (execution → test case → requirements); defect edit with clearing `execution_id`/`assigned_to` | FR-DEF-03/04 | Medium |
| Deprecated test case hides the execution form; executions panel excludes Deprecated | FR-EXE-01 | Medium |
| Execution detail panel, delete by Admin, date-range filter (`from`/`to` values) | FR-EXE-03 | Medium |
| Stored-session role refresh (`/auth/me` returns a different role); `/auth/me` network failure keeps the session | FR-AUTH-05 | Medium |
| 401 mid-session on pages other than Dashboard; 401 during `logout` | FR-AUTH-03/04 | Low |
| Network-error rendering on a page (not only in the client unit test) | frontend standard | Low |
| Keyboard operation and focus management; automated a11y check (e.g. axe) | frontend standard | Medium |
| CSV: export button disabled state while busy; all five file names | FR-EXP-01 | Low |
| Whole-app **Playwright E2E** journeys (test-strategy §5) | FR-DASH-05, FR-AUTH, FR-EXP | Medium (not started; `automation/e2e/` absent) |
| Contract test (frontend types vs the backend OpenAPI schema) to catch drift | all | Medium |

## 6. Requirement-to-test traceability (reconstructed by this review)

"Covered" means a test exists that, by reading, exercises the behaviour. It does **not** mean the test passed; nothing was run.

| Requirement | UI feature | Existing Vitest test(s) | Verdict |
|-------------|-----------|-------------------------|---------|
| FR-AUTH-01 | Login success/failure | `auth.test.tsx` (sign in, invalid credentials, validation) | Covered (statically) |
| FR-AUTH-03 | Expired session handling | `auth.test.tsx` (401 → login with notice), `client.test.ts` (401 handler, expired storage) | Covered |
| FR-AUTH-04 | Logout revokes | `auth.test.tsx` (sign out) | Covered (admin revoke: gap) |
| FR-AUTH-05 | RBAC in UI | `navigation.test.tsx`, `client.test.ts` (403 message) | Covered (partial) |
| FR-AUTH-07 | User admin | `workflows.test.tsx` (create, validation, 409) | Partial |
| FR-REQ-01/02 | Requirements list/create/filter | `dashboard-requirements.test.tsx` | Partial (no edit, no paging) |
| FR-REQ-03 | Link | `dashboard-requirements.test.tsx` (link) | Partial (no unlink) |
| FR-REQ-04 | Delete (Admin) | `navigation.test.tsx` (button visibility only) | Gap |
| FR-REQ-05 | Coverage visibility | Traceability test | Partial (see M-4) |
| FR-TC-01..03 | Test case CRUD/filter | `workflows.test.tsx` (list, validation) | Partial (no create success, edit, filter, link) |
| FR-TC-04 | Delete | None | Gap |
| FR-EXE-01 | Record execution | `workflows.test.tsx` (payload, overlong env) | Covered |
| FR-EXE-03 | Filter executions | `workflows.test.tsx` (result filter) | Partial |
| FR-EXE-04 | Requirement traceability | Traceability test | Covered |
| FR-DEF-01/02 | Create, transitions | `workflows.test.tsx` | Covered |
| FR-DEF-03/04 | Assignment, trace | Validation only | Partial |
| FR-DEF-05 | Delete (Admin) | `workflows.test.tsx` (admin delete) | Covered |
| FR-DASH-01..05 | Dashboard metrics, empty, error | `dashboard-requirements.test.tsx` | Covered |
| FR-EXP-01..03 | CSV download | `workflows.test.tsx` (Reports) | Covered (injection is server-side) |
| NFR-SEC-04 | No hardcoded base URL | `client.test.ts` (missing env) | Covered |
| Frontend standard: validation | `validation.test.ts` + form tests | Covered |
| Frontend standard: accessibility / keyboard | None automated | Gap |

## 7. Defects summary

No functional defect against the backend contract was confirmed, because nothing was executed. Candidate defects, to be confirmed by running or exercising the app:

| ID | Severity | Summary |
|----|----------|---------|
| M-1 | Medium | Pager disappears and the list stays empty after deleting the last row of the last page |
| M-2 | Medium | Silent 100-item truncation of pickers (cannot link or execute beyond 100) |
| M-3 | Medium | Defect execution/assignee entered as numeric IDs; Testers cannot look up user IDs |
| M-7 | Medium | Detail panels keep old data while loading, and execution form state is not reset when the record changes |
| L-1, L-2 | Low | Focus loss after link/unlink; immediate `revokeObjectURL` may cancel downloads in some browsers |

## 8. Verification steps (to be run by the owner; not run by this review)

Prerequisites: Node.js 18+, backend running with `TESTPILOT_CORS_ORIGIN=http://localhost:5173`, synthetic users only.

```powershell
cd frontend
npm install
npm run typecheck
npm test
npm run build
```

Expected outcomes: typecheck exits 0, all Vitest tests pass, the build writes `dist/`, and `package-lock.json` is created.

Then:

1. Record the real counts and output under `evidence/`.
2. Manually check M-1 (create 26 requirements, delete the one on page 2), M-7 (switch rows while a form is half filled) and the logout and 401 flows.
3. Update `docs/frontend.md` §7 and the README status from "NOT RUN" only after those runs succeed.

## 9. Risks and recommendations

1. **Run the tooling first (H-1).** Every conclusion here is unverified. Commit the lockfile.
2. Fix M-1 and M-7 (small, self-contained) and add regression tests for them.
3. Add the missing tests in §5.2 (delete, edit, link/unlink, requirement-linked test case creation, user admin actions, pagination). Add requirement IDs to test names or describe blocks, and correct `FR-EXEC` to `FR-EXE` in the code comments and `frontend.md` §6.
4. Decide with the backend owner how Testers should pick execution and assignee records (M-3), and whether list endpoints should expose a link count or latest result for FR-REQ-05 and FR-TC-02 (M-4).
5. Add rows for the frontend tests to the `test-strategy.md` §4 traceability table, and fix the Tester "read-only on users" statement in `requirements.md` §2.
6. Add an automated accessibility check and the Playwright journeys in `test-strategy.md` §5 (needs approval for new dependencies), and consider ESLint (also a new dependency).
7. Treat `sessionStorage` token storage as accepted residual XSS risk, as `frontend.md` §4 does, and add a Content-Security-Policy at deployment time.

---

## 10. Follow-up validation of the Developer's remediation (2026-12-21)

**Method and status: STATIC ONLY. NOTHING WAS EXECUTED.** No `npm`, `tsc`, `vitest`, build or any other shell command was run, and no frontend code was modified. All verdicts below come from reading the source and tests, so every "resolved" means "the code appears to address it". Nothing is proven until the commands in §10.7 are run. No pass or fail counts exist.

Files re-read: `client.ts`, `client.test.ts`, `test/helpers.tsx`, `tsconfig.json`, `package.json`, `lib/hooks.ts`, `components/Pagination.tsx`, `RequirementsPage`, `TestCasesPage`, `ExecutionsPage`, `DefectsPage`, `UsersPage` (labels and disabled states only), `ExecutionForm`, `Fields`, `Feedback`, `validation.ts` (grep), `management.test.tsx`, `workflows.test.tsx` (export section), `auth.test.tsx` (grep), and `docs/frontend.md`.

### 10.1 Check 1: `client.test.ts` TS18046 fixes

**Verdict: sound.**
- `rejection()` returns the caught value as `unknown`. It throws "Expected the promise to reject" when nothing rejects, so a missing rejection still fails the test.
- `assertApiError(value: unknown): asserts value is ApiError` wraps `expect(value).toBeInstanceOf(ApiError)`. It is a real runtime check plus real narrowing. It is a function declaration, so the explicit-annotation rule for assertion functions is met.
- `tsconfig.json` still has `strict: true`, `noUnusedLocals` and `noUnusedParameters`. I found no `any`, `as` casts or `@ts-` directives added to silence errors. Tests still assert status, code and message individually.
- The 204 test now uses `/auth/login` with `auth:false`, which resolves my earlier note that `/auth/logout` was misleading.

### 10.2 Check 2: `readBlobText`

**Verdict: genuine fix, no weakening.**
- It tries `blob.text()`, then `new Response(blob).text()`, then `FileReader`. If none works, the final promise rejects, so it cannot silently return an empty string.
- The content assertion is still exact equality, and the filename assertion is still `toBe("requirements.csv")`.
- The `catch {}` around the Response path only falls through to the next reader. That is acceptable.
- The helper is used only in `client.test.ts`. `workflows.test.tsx` asserts the filename through the anchor's `download` value and does not assert the blob content. That is fine, because content is covered in `client.test.ts`.
- **Unverified:** whether jsdom 25's `Blob` lacks `.text()`. The helper works either way.

### 10.3 Check 3: earlier findings

| ID | Status | Evidence and remaining gap |
|----|--------|----------------------------|
| H-1 | **Partly resolved** | `package-lock.json` now exists and `node_modules` is present. That is evidence the owner ran `npm install`, but not that tests or the build pass. `docs/frontend.md` line ~5 still says no lockfile exists, so check that line. |
| M-1 | **Resolved (static)** | `useClampOffset` in `hooks.ts` steps back to the last non-empty page. It is wired into the requirements, test cases, executions and defects lists. `Pagination` also renders when `offset > 0`. The test is "steps back a page…(M-1)". The clamp is not wired into the Users page. Check whether `UsersPage` needs it (it has no delete, so it is only a risk if the total shrinks). |
| M-2 | **Resolved (notice only)** | `PickerLimitNotice` is shown when `total > 100` (`role="note"`). The pickers are still capped at 100, so nothing is fixed for users with more than 100 records. A test covers the requirements-detail picker only. The test case form, the executions picker and the filter dropdown have the same code but no test. |
| M-3 | **Mitigated, not fixed** | The hint explains that Testers need IDs from an Admin. The execution ID is a free-text number. The root cause (no `GET /users` for Testers) is a backend decision. Keep it open as a product decision. |
| M-4 | **Mostly resolved** | New filters: executions `test_case_id` and `executed_by`; test cases `requirement_id`; defects `execution_id` and `assigned_to`. Invalid IDs are dropped by `positiveInt`. Still missing: the latest outcome in the requirements list (FR-REQ-05), an untraced flag in the test case **list** (only the detail panel shows "Untraced:"), and filters on exports. `frontend.md` documents these as limitations. |
| M-5 | **Resolved** | Describe blocks now carry requirement IDs. A grep for `FR-EXEC` across `frontend/src` finds nothing. The `docs/frontend.md` §6 sub-IDs were reported fixed. The new `FR-EXE-01`/`FR-EXE-03` use matches `requirements.md`. Individual `it()` titles still mostly lack IDs. The describe-level IDs are enough for reviewers. The `test-strategy.md` §4 table has still not been updated (not checked, outside the frontend). |
| M-6 | **Mostly resolved** | New tests cover delete with confirm, cancel and 409; edit; paging; link/unlink; user role, deactivate, revoke and reset password. Still absent: create-requirement and create-defect flows beyond the earlier tests, defect transitions beyond the earlier tests, and the ExecutionDetail panel. Also absent: logout, change-password success, the routing guard on a direct visit with the wrong role, 401 mid-session, and the Users page create flow. I did not re-verify the earlier files for these. |
| M-7 | **Resolved (static)** | Details use `key={viewing}`, and `ExecutionForm` has `key={tc.id}` or `key={tcId}`. Tests cover "hides the old record while another one loads" and "resets the execution form". |
| L-1 | **Resolved (static)** | The panel stays mounted during reload (`loading && !data` guard). The section has `tabIndex={-1}` and a `ref`, and focus moves to it after link or unlink. The test is "…keeps focus in the panel". Defects and test case details do not need it (no disappearing control). |
| L-2 | **Resolved** | `saveBlob` revokes after `REVOKE_DELAY_MS` (10 s). See N-3 for a test side effect. |
| L-3 | **Resolved** | `useDebouncedValue(q, 300)` is used by the requirements and test cases pages. |
| L-4 | **Not resolved (low)** | `maxLen` still measures `value.trim().length`. For description, preconditions and notes the backend does not strip, so 5000 chars plus trailing whitespace passes the client check and gets a 422. The server message is shown, so the effect is cosmetic. |
| L-5 | **Resolved** | The reset-password form has `saving` with "Resetting…". |
| L-6 | **Not verified** | I did not re-open the date-range check in `ExecutionsPage`. The code shows no from ≤ to validation, so I treat it as still open (the backend returns an error that is displayed). |
| L-7 | **Not resolved** | There is still no route-change focus or title update. I saw nothing in the files read. Low. |
| L-8, L-9, L-10, L-11 | **Not re-checked** | Out of scope for the files changed. L-9 (delete offered for linked requirements) is now at least covered by a 409 message test. |
| T-1 | **Unchanged, low risk** | `mockImplementation(function (this: HTMLAnchorElement) {…})` is still used at `workflows.test.tsx:219`. A function with an explicit `this` parameter should be assignable to the target type, so this probably compiles. It is unverified. |
| Test-quality items | **Resolved** | In `auth.test.tsx` the assertions moved out of the fetch handler (`posted`, `authHeader` are captured and asserted afterwards, lines ~58–60). The logout example is gone. |

### 10.4 Check 4: new tests against the component DOM

I traced `management.test.tsx` against the components. Most selectors line up with the DOM.

- **Labels.** Required fields render `Title *` through an `aria-hidden` span, and the tests use the regex `/Title/`, `/Steps/`, `/Expected result/` and `/New password/`. Non-required fields (`Environment`, `Execution ID`, `Assignee user ID`, `Search`) use exact strings, which match. Correct.
- **Buttons.** The `aria-label` values `View/Edit/Delete <KEY>`, `Delete execution 9`, `Role for <user>`, `Deactivate <user>`, `Revoke sessions for <user>` and `Reset password for <user>` match the pages. The submit button "Reset password" does not clash with the longer aria-labels because matching is exact.
- **Regions.** `section aria-label=…` has an implicit `region` role, so `findByRole("region", {name})` is valid.
- **Types.** The `FakeHandler` type accepts `Promise<Response>` (used by the M-7 gate) and `undefined`. `wrote(calls: unknown[][], …)` accepts `mock.calls`. I see no obvious type error. `noImplicitReturns` is not set.
- **M-1 test.** After the delete, the stub returns an empty page at offset 25 (total 25). `useClampOffset` computes offset 0 and the list shows `REQ-001`. The logic matches.
- **Debounce test.** `userEvent.type` runs without a delay, so three keystrokes finish well inside 300 ms, and the assertion that `q=a` and `q=ab` were never requested holds. **Flake risk (low):** on a very slow runner, a stall of more than 300 ms between keystrokes would make this fail. `frontend.md` §7 documents the caveat. Fake timers would remove the risk.
- **Remaining observations (none blocking):**
  - **N-1 (Low): detail-panel tests that check `getByText` on concatenated text.** The assertion `Requirements: REQ-001 — User can log in` relies on React putting `Requirements:`, `{" "}` and the joined string in one `<li>`. Testing Library joins an element's own text nodes, so it should match. Unverified.
  - **N-2 (Low): the edit-requirement test asserts an exact `toEqual` of four fields.** I did not re-read `RequirementForm` (lines 1–60), so whether it sends exactly those four keys is unverified. If the form omits or adds a key, this fails. That is a correct strict assertion, not a weakness.
  - **N-3 (Low/Medium): a pending 10 s timer after the export tests.** `saveBlob` now schedules `URL.revokeObjectURL` with a real timer. `workflows.test.tsx` restores `URL.revokeObjectURL` to the original value in `afterEach`, and that original is probably `undefined` in jsdom. If the test file lives longer than 10 s, the timer would throw a `TypeError` as an unhandled error, which vitest reports as a run failure. The file probably ends sooner, so this is a latent risk. Fix: use fake timers, or stub `revokeObjectURL` permanently for the file. The `saveBlob` unit test in `client.test.ts` already uses fake timers correctly.
  - **N-4 (Low): the "Reports safety note" test stubs the API with a handler that returns `undefined` for everything.** `findByText(/Protected View/)` is the only assertion. That is fine, but it only proves the wording is present.
  - **N-5 (Info): `role="status"` appears in both `Loading` and `Notice`.** No new test uses `getByRole("status")`. I saw nothing ambiguous.

### 10.5 Check 5: skipped or weakened tests

- A grep for `.skip`, `.todo`, `.only`, `xit`, `xdescribe` and `it.fails` across `frontend/src` finds none. The only `skip` match is the CSS class `.skip-link`.
- I compared the assertions with what I recorded in turn 1. I found no assertion that was replaced by a weaker one. The weak `findAllByText().length > 0` cases were not re-checked individually, so confirm them in review.
- **I cannot prove no assertion was removed**, because I have no copy of the earlier files. Use `git diff` on the test files (owner action).

### 10.6 Check 6: `docs/frontend.md`

**Verdict: sensible, with three corrections needed.**
1. The status line (about line 5) still says no `package-lock.json` exists. The file exists now, so update it.
2. §10 (dependency audit) reports `vitest` and `esbuild`/`vite` advisories. I did not see the `npm audit` output, so those versions and severities are **unverified** by this review. The advice (upgrade coherently, avoid `--force`) is reasonable. State in the doc who ran the audit, on which date, and with which command.
3. §9 notes that the backend CSV sanitiser does not neutralise a leading newline (it prefixes only `= + - @ \t \r`). That is a genuine backend gap. It is correctly listed as a follow-up and not hidden. Keep it open.
- The limitation notes for M-2, M-3, FR-REQ-05 and FR-TC-02 are honest, and the test list marks everything "NOT RUN". Good.

### 10.7 Remaining defects and gaps

| # | Severity | Item |
|---|----------|------|
| R-1 | High (process) | Still no executed evidence. Run the commands below and record results. Until then, all of the above is unverified. |
| R-2 | Medium | N-3: pending real 10 s revoke timer after the export tests can raise an unhandled error if the file runs long. |
| R-3 | Medium | Backend CSV formula sanitiser misses a leading newline (backend defect, outside this scope; `frontend.md` §9). |
| R-4 | Low-Medium | M-3 / M-4 residual: Testers cannot look up users; no latest-outcome column in the requirements list; no untraced flag in the test case list; exports have no filters. |
| R-5 | Low | M-2: pickers still capped at 100 (a notice only); the notice is tested in one place. |
| R-6 | Low | L-4 `maxLen` trims before measuring; L-6 no date-order check; L-7 no route-change focus or title. |
| R-7 | Low | N-1/N-2 selector assumptions to confirm on first run; debounce test has a small timing risk. |
| R-8 | Low | `docs/frontend.md` status line still says no lockfile; the audit provenance is not stated. `test-strategy.md` §4 and the `requirements.md` §2 Tester "read-only on users" wording were not updated (not re-checked). |

### 10.8 Verification steps for the owner (not run by this review)

From `frontend\`:
1. `npm ci` (uses the committed lockfile).
2. `npm run typecheck` (runs `tsc --noEmit`; checks the TS18046 fixes and the new tests).
3. `npm test` (runs `vitest run`). Record pass and fail counts, and investigate any selector failures in `management.test.tsx`.
4. `npm run build`.
5. `git diff -- frontend/src` on the `*.test.ts(x)` files to confirm no assertion was removed or weakened.
6. `npm audit` and record the output in `docs/frontend.md` §10 with the date.
