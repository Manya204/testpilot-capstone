# Frontend Static Security Review (issue #7)

> Produced by the Security agent. Static review only; nothing was executed.

**Status:** AI-generated and unverified until human review.

**Method:** Static read of `frontend/` (excluding `*.test.*`) against `backend/app` main/config/deps/errors/exports; compared with `docs/security-review.md` and `docs/frontend.md`. Line numbers are approximate.

**Not done:** Nothing executed (no build, tests, `npm audit`, dependency scan). There is no `package-lock.json`, so installed versions are unknown. Not every page component or backend router was read (RBAC claims rest on `docs/security-review.md` plus the `deps.py` role dependency). Deployment, TLS and proxy are unknown.

**No Critical or High findings.**

## Findings summary

| ID | Severity | Title | Status |
|----|----------|-------|--------|
| FSR-01 | Medium | No CSP or framing protection while bearer token sits in sessionStorage | Confirmed gap; deploy-time policy |
| FSR-02 | Low | No lockfile; caret ranges on Vite 5 / Vitest 2 | Confirmed; CVE status not assessed |
| FSR-03 | Low | CSV safety depends entirely on server; client adds none | Confirmed (backend SEC-10 gaps) |
| FSR-04 | Low | API base URL scheme not validated (cleartext HTTP possible) | Confirmed |
| FSR-05 | Low | Logout best-effort; failed revoke leaves token valid server-side | Confirmed |
| FSR-06 | Low | Role in sessionStorage tamperable; UI relies on it for gating | Confirmed; server is authority |
| FSR-07 | Info | Server error messages shown verbatim | Confirmed; low risk |
| FSR-08 | Info | Content-Disposition not CORS-exposed; fallback filename used | Confirmed; docs note it |

## Findings

### FSR-01 (Medium) No CSP/framing protection

- **Location:** `frontend/index.html:1-12`, `vite.config.ts`, `src/auth/sessionStorage.ts:1-14,24-26`.
- **Evidence:** No CSP meta tag; Vite config sets no headers; backend adds no security headers (SEC-08); token and user object are stored as JSON in sessionStorage, readable by any script on the origin; docs mark CSP `[PROPOSED]`.
- **Impact:** Any XSS could steal the 8-hour token; no sink exists today, so CSP is the main defence-in-depth. Clickjacking cannot be prevented by a meta tag; it needs a `frame-ancestors` response header.
- **Fix:** The host/proxy serving `dist/` sends:
  - `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self' <API origin>; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'`
  - `X-Content-Type-Options: nosniff`
  - `Referrer-Policy: no-referrer`
  - HSTS once TLS is in place.

  The Vite production build emits no inline scripts, so `script-src 'self'` is workable. Document the headers in `docs/frontend.md`.

### FSR-02 (Low) Dependency governance

- **Location:** `frontend/package.json:14-28`.
- **Evidence:** Runtime dependencies are only `react` and `react-dom` (`^18.3.1`). Dev dependencies use `^` ranges: `vite ^5.4.10`, `vitest ^2.1.4`, `jsdom ^25`. There is no `package-lock.json`, so installs are not reproducible. Older Vite 5.x/esbuild have had dev-server file-read and cross-origin issues (not verified against an advisory feed).
- **Impact:** Dev-server exposure on a developer machine and supply-chain drift; production output is static.
- **Fix:** Commit a lockfile after `npm install`; run `npm audit` in CI; keep Vite at the latest 5.4.x patch; do not expose the dev server beyond localhost (optionally set `server.host` explicitly).

### FSR-03 (Low) CSV/formula injection is server-only

- **Location:** `frontend/src/pages/ReportsPage.tsx:20-30,40`; `src/api/client.ts:121-136`; backend `app/services/exports.py:13-22`.
- **Evidence:** The client downloads the blob unchanged; the page claims formulas are neutralised by the server. The server prefixes `'` for cells starting with `=`, `+`, `-`, `@`, `\t`, `\r`; a leading `\n` or whitespace before a formula character is not covered (backend SEC-10).
- **Impact:** Defence in depth. User-supplied fields (title, description, notes, steps) could carry a payload that fires when an Admin opens the CSV.
- **Fix:** Backend strips leading whitespace/control characters and adds `\n` to dangerous prefixes; UI shows a short warning to open in protected view or use plain-text import; add backend tests with `=HYPERLINK(...)`, `\n=1+1`, `' =1+1'`.
- **Already good:** Token is sent via header, never URL; blob URLs are revoked after use.

### FSR-04 (Low) API base URL scheme not validated

- **Location:** `src/api/client.ts:44-50`, `.env.example:4`.
- **Evidence:** `getApiBaseUrl` only checks non-empty and strips trailing slashes. A production build pointed at `http://` would send tokens/passwords in cleartext. The example is plain HTTP on loopback (fine locally). `VITE_*` values are baked into the public bundle and are never secrets.
- **Fix:** In production builds (`import.meta.env.PROD`) require `https:` unless loopback; note in `docs/frontend.md` that `VITE_` values are public.

### FSR-05 (Low) Logout best-effort

- **Location:** `src/auth/AuthContext.tsx:68-76`.
- **Evidence:** If `authApi.logout()` fails (e.g. network), the error is swallowed and local state is cleared; the token stays valid server-side for up to 8 hours; no idle timeout (SEC-06).
- **Impact:** A token copied before logout stays usable.
- **Fix:** Retry the revoke or warn on failure; consider a shorter TTL or idle timeout on the backend.

### FSR-06 (Low) Client-side role gating

- **Location:** `src/auth/AuthContext.tsx:12,83`; `src/nav.ts:7-16`; `src/components/Layout.tsx:8`; `src/pages/UsersPage.tsx:116-122`; `isAdmin` checks at `DefectsPage.tsx:137,221` and `RequirementsPage.tsx:182,276`.
- **Evidence:** `isAdmin` derives from `user.role` loaded from sessionStorage, which a user can edit. Startup `GET /auth/me` re-validation refreshes the role (UI shows "Restoring session…"); if `/auth/me` fails with a non-401, the stored role is kept. The backend enforces RBAC on every request via `require_role` and `AnyUser`; sessions are revoked on role change.
- **Impact:** Tampering changes only UI display; admin endpoints still return 403 and the UI handles 403 by keeping the session and showing a permission message (intended).
- **Fix:** Note in docs that UI gating is cosmetic; optionally treat the role as unverified on `/auth/me` network failure.
- **Not verified:** Individual backend routers' Admin-only claims; relied on `docs/security-review.md`.

### FSR-07 (Info) Error message leakage

- **Location:** `src/api/client.ts:59-75,151-160`; `src/components/Feedback.tsx:28-39`.
- **Evidence:** Server `error.message` is shown for statuses other than 401/403. The backend returns generic messages (generic 500; 422 details limited to loc/msg/type). The client maps 401/403 to fixed text and unknown errors to generic text; the missing-config error names `VITE_API_BASE_URL` (not sensitive).
- **Impact:** Minimal; React escapes output.
- **Fix:** None required; keep backend messages free of internals.

### FSR-08 (Info) Content-Disposition not exposed by CORS

- **Location:** `src/api/client.ts:121-128`; backend `app/main.py:13-18`.
- **Evidence:** CORS has no `expose_headers`, so the client uses a fallback filename. If exposed, the server-provided filename would be assigned to `anchor.download`; browsers sanitise it and the server uses fixed names.
- **Impact:** None today.
- **Fix:** If exposed, whitelist the filename against `^[A-Za-z0-9._-]+$`.

## Checked, no issue

- **XSS sinks:** grep of non-test source for `dangerouslySetInnerHTML`, `innerHTML`, `eval(`, `new Function`, `insertAdjacent` found none; user data is rendered as escaped React text.
- **Token storage:** sessionStorage only (no localStorage/cookies); malformed/expired entries are discarded; token only in the `Authorization` header.
- **401/403 handling:** 401 on an authenticated request clears the session with an expired notice; `invalid_credentials` does not log out; 403 keeps the session.
- **Hash routing:** route is checked against the `NAV_ITEMS` allowlist before `PAGES[route]`; unknown routes go to not-found; links are built from constants; no open redirect.
- **Secrets:** no hardcoded credentials or backend URLs; test token is synthetic; `.env.example` holds a placeholder only.
- **CORS:** single configured origin, allowlisted methods/headers, no credentials mode (correct for bearer auth).
- **Password fields:** `type=password`, correct `autoComplete`, client validation mirrors backend, server authoritative.

## Overall

The frontend follows its documented security design well: small dependency footprint, no XSS sinks, header-only token use, sensible 401/403 handling. The main gap is deploy-time: no CSP/framing protection around a token any XSS could read (FSR-01). The rest is hardening: lockfile/audit (FSR-02), CSV safety beyond the server (FSR-03), HTTPS enforcement (FSR-04).

## Limitations and unresolved items

- Static only; nothing was built or run; no dependency scan; `docs/frontend.md` says verification is NOT RUN.
- Not fully read: all page components in detail, `Fields.tsx`, `format.ts`, rest of `endpoints.ts` (grepped for sinks only).
- Backend login 401 code for wrong current password (`invalid_credentials`) is assumed from a client comment, not verified in `services/auth.py`.
- Unresolved decisions: CSP/headers committed at deploy time; TLS in deployment; idle timeout and session cap; backend CSV hardening.
- Re-run this review after `npm install` produces a lockfile and `npm audit` has been run.

## Follow-up validation of remediation (static only)

Related issue: #7 (frontend static security review).

**Status:** AI-generated, unverified until human review. This follow-up is a static read of source and docs. No build, tests, `npm audit` or install was run, and no advisory feed was queried. Installed versions were read from `frontend/node_modules/**/package.json`; this is not a scan.

**Method limit:** Not every page component was re-read. Non-test `src` was grepped for `dangerouslySetInnerHTML`, `innerHTML`, `eval(`, `new Function`, `window.open`, `postMessage`, `localStorage` and `.href` assignments. The only `.href=` is the blob anchor in `saveBlob`.

**Note on IDs and severities:** Severities below are the re-validated status, and may differ from the original findings above. FSR-09 and FSR-10 are new in this follow-up.

> **FSR-09 is being fixed by the Developer and is not yet re-validated.** It must be re-checked after the fix.

### Summary table

| ID | Severity | Topic | Status |
|----|----------|-------|--------|
| FSR-09 | Medium | Regression: `useEffect(` missing in `AuthProvider`, so the 401 handler is never registered | New, confirmed statically. Fix in progress (Developer); not yet re-validated |
| FSR-01 | Low | CSP/headers documented | Mostly closed; deploy-time; untested |
| FSR-02 | Low | Lockfile/audit | Partly closed; docs inconsistent |
| FSR-03 | Low | CSV note | Closed in UI; backend gap remains |
| FSR-04 | Low | `validateApiBaseUrl` | Closed for the stated attack; hardening gaps remain |
| FSR-05 | Info | Logout warning | Closed; no retry |
| FSR-06 | Info | Role-gating notes | Closed |
| FSR-08 | Low | `safeFilename` and delayed revoke | Closed for traversal; extension not enforced |
| FSR-10 | Info | `npm audit` analysis | Directionally accurate; some claims unverifiable |

### FSR-09 (Medium) Session-expiry handler never registered

- **Location:** `frontend/src/auth/AuthContext.tsx:27-33`.
- **Evidence:** Line 27 reads `const [logoutWarning, setLogoutWarning] = useState(false);(() => {`. The `useEffect` identifier is gone. The `setUnauthorizedHandler(...)` block is a bare parenthesised arrow function followed by `, []`, which is a comma expression and is never called. A grep for `useEffect(` finds only line 36 (the `/auth/me` effect).
- **Consequence:** `client.ts` still calls `clearSession()` and then `unauthorizedHandler?.()`. The handler is `null`, so React state is never updated.
- **Likely cause:** Edit artifact (inferred).
- **Effect:** On a 401 the token is cleared from `sessionStorage` but the user stays set. The app keeps rendering the authenticated shell, with no "session expired" notice or redirect, and later calls fail.
- **Not an authorization bypass:** The server still rejects the requests. It does regress the session-expiry handling described in FSR-05 and `docs/frontend.md` §4.
- **Expected test/type impact (not confirmed):** TypeScript may flag the dangling expression, and the session-expiry tests in `auth.test.tsx` should fail.
- **Fix:** Restore `useEffect(() => {`, re-run typecheck and tests, and keep the expiry test green.
- **Status:** Being fixed by the Developer. Not yet re-validated.

### FSR-01 (Low) CSP and security headers

- The recommended header set is sound: `default-src 'self'`, `script-src 'self'`, `object-src 'none'`, `base-uri 'none'`, `frame-ancestors 'none'`, `form-action 'self'`, `connect-src` set to the API origin, `nosniff`, `Referrer-Policy` and HSTS.
- The docs correctly state that the host or proxy must set these headers, because `frame-ancestors` is ignored in a `<meta>` tag. They also state the set is untested against a production build.
- There are no `style={{...}}` attributes in non-test source and no inline script in `index.html`, so `style-src 'self'` is plausible.
- **Remaining:** `index.html` has no baseline meta CSP. Add a verified deployment checklist item. Optionally add `Cache-Control: no-store` for `index.html`. Nothing in the repo enforces or tests the headers.

### FSR-02 (Low) Lockfile and audit

- `package-lock.json` now exists and `node_modules` is installed: vite 5.4.21, vitest 2.1.9, vite-node 2.1.9, @vitest/mocker 2.1.9, tinypool 1.1.1, esbuild 0.21.5.
- `docs/frontend.md` is stale. It says "No package-lock.json exists until npm install", §9 says "no lockfile yet", and §10 says "npm was not run" while quoting audit output.
- **Fix:** Correct the docs. Keep `npm ci` and `npm audit --audit-level=high` in CI.

### FSR-03 (Low) CSV/formula injection

- `ReportsPage` now advises Protected View or text import, no macros or external content, and notes that exports are unfiltered. This matches the code and `docs/frontend.md` §8.
- **Remaining:** `backend/app/services/exports.py:14` has `_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")`. It lacks a leading `\n` and any whitespace handling (backend SEC-10, listed in §11).
- The text "neutralised by the server" overstates the protection. Prefer "neutralised for common cases".

### FSR-04 (Low) API base URL validation

Reviewed in `client.ts:44-71`. This was reasoned against the WHATWG URL parser and **not executed**.

- **Closed for the stated attack:**
  - The hostname comes from `new URL(base)`, so lookalikes and userinfo do not pass as loopback. Rejected: `localhost.evil.com`, `localhost@evil.com`, `127.0.0.1@evil.com`, `evil.com#@localhost`.
  - Trailing-dot `localhost.` fails closed.
  - `127.1` and `0x7f.1` normalise to `127.0.0.1`, which is acceptable.
  - Bracketed IPv6 `[::1]` matches.
  - Non-https schemes (`ftp:`, `file:`, `javascript:`) with an empty or non-loopback host are rejected in production.
  - An invalid URL gives a distinct configuration error that is surfaced to the UI.
- **Config-time gaps:**
  - It returns the original string (`base.replace(/\/+$/, "")`), not `parsed.href`.
  - It does not reject userinfo (`https://user:pw@host`), query, fragment or path. Credentials in a `VITE_` value would be public in the bundle. `fetch` rejects URLs with embedded credentials, so this fails as a network error.
  - **Recommendation:** Reject username, password, search and hash, and use the normalised value.
- The check applies only when `import.meta.env.PROD`. Dev can use any http host, which is acceptable. Keep a production build in CI.
- The loopback exception in production is intentional. Document it as an accepted risk.
- The check runs per request (performance only).

### FSR-05 (Info) Logout warning

- `logout()` in `AuthContext.tsx:64-75` sets `revokeFailed` for any failure except `ApiError` 401, and always clears local state.
- `LoginPage.tsx:41-45` shows the notice, and the flag is reset on login.
- There is no retry or reconciliation, so the token may stay valid server-side for up to the 8 h TTL. Optionally use a shorter TTL or an idle timeout (SEC-06).
- The 401 handler registration is broken until FSR-09 is fixed. The logout path itself does not depend on it.

### FSR-06 (Info) Role-gating notes

- `docs/frontend.md` §5 and §9 say gating is cosmetic and the server enforces RBAC. The code matches: `UsersPage.tsx:116-122` makes no request for a non-admin.
- **Minor:** A non-401 failure of `/auth/me` keeps the stored role (UI display only).

### FSR-08 (Low) `safeFilename` and delayed revoke

- **`safeFilename` (`client.ts:135-140`):** The regex `^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$` plus a `..` check is safe against path traversal. It allows no `/`, `\`, `:`, whitespace, leading dot or control characters, and it is anchored. JS `$` without the `m` flag does not match before a trailing newline. The name is rendered via React text.
- **Nits:**
  - The extension is not enforced (`x.bat` and `x.html` are accepted). Recommend `\.csv$`.
  - Windows reserved names (`con.csv`, `nul`) and trailing dots match, with low impact.
  - The `filename*=` form is ignored (the fallback applies).
  - The header is not readable cross-origin without `expose_headers`, so the fallback is used in practice.
- **Delayed revoke (10 s `setTimeout`):** Acceptable. It is a same-origin blob URL and `anchor.download` forces a download. The cost is memory for 10 s. It adds no new sink.

### FSR-10 (Info) `npm audit` analysis

- **Accurate from the repo:**
  - `package.json` is unchanged.
  - vitest, @vitest/mocker, tinypool, vite-node, vite and esbuild are devDependencies.
  - `dist` ships only the compiled app with the React/React DOM runtime. esbuild's build-time use is not shipped.
  - Installed vite 5.4.21 and esbuild 0.21.5 cannot reach an esbuild fix without a Vite major, because Vite 5 pins the 0.21 line. A coherent upgrade is needed.
  - The "dev server only on localhost" advice matches the advisory class.
- **Not verifiable statically:**
  - The "critical" label and the exact ranges (vitest <=4.1.10, vite <=6.4.5). Installed vitest is 2.1.9.
  - The breaking-change notes (general knowledge) and the peer ranges.
  - The vitest/tinypool risk should state its conditions: do not run `vitest --ui` or `--api` exposed on a network.
- **Residual risk:** Developer machine and CI, not production. It is acceptable if dev/test stays on localhost or isolated CI, the lockfile is committed and the upgrade is scheduled. The dev-only claim is plausible but not proven until `npm audit` is run.

### Remaining actions

| # | Action | Related |
|---|--------|---------|
| 1 | Fix the missing `useEffect` (Developer, in progress), then run typecheck and tests and re-validate | FSR-09 |
| 2 | Update `docs/frontend.md` lockfile and verification inconsistencies | FSR-02 |
| 3 | Harden `validateApiBaseUrl`: reject credentials, query and fragment; return the normalised URL | FSR-04 |
| 4 | Enforce `.csv` in `safeFilename` | FSR-08 |
| 5 | Backend CSV hardening and CORS `expose_headers` remain open | SEC-10, FSR-03, FSR-08 |
| 6 | Verify CSP/headers on a real production build at deploy time | FSR-01 |
| 7 | Re-run `npm audit` and plan the full upgrade | FSR-02, FSR-10 |

### Verification after remediation

Commands are taken from the findings above and have not been run for this follow-up. Use the typecheck and test scripts defined in `frontend/package.json`.

1. Confirm `useEffect(` now precedes the `setUnauthorizedHandler` block in `frontend/src/auth/AuthContext.tsx`. A grep for `useEffect(` should find two occurrences.
2. Run the frontend typecheck and tests. Expected: no dangling-expression error, and the session-expiry tests in `auth.test.tsx` pass.
3. From `frontend/`, run `npm ci` and `npm audit --audit-level=high`, and record the actual output.

### Limitations of this follow-up

- Static only. The effect of FSR-09 on typecheck and tests is inferred.
- Not re-read in full: remaining page components, `Fields.tsx`, `Pagination.tsx`, `endpoints.ts` and test files.
- Advisory IDs, ranges and fixed versions are unverified.
- Deployment headers, TLS and CORS configuration are unknown.
- Unresolved: backend session TTL/idle timeout, CSP enforcement at deploy time, and the timing of the dependency upgrade.
