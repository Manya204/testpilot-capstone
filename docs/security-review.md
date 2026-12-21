# TestPilot Backend: Static Security Review

| Field | Value |
| ----- | ----- |
| Date | 2026-12-21 |
| Reviewer | Security agent (static review) |
| Status | AI-generated; unverified until human review |
| Related GitHub issue | Not specified (to be added) |

> **Note:** This report is AI-generated and must be treated as unverified until reviewed by a human. No findings have been independently confirmed by execution or testing.

**Scope:** backend/app/** (routers, services, repositories, db, security, config, errors, cli), backend/schema.sql, .env.example, requirements.txt, and intended policy in docs/architecture.md, requirements.md, api-specification.md, database-schema.md.

**Method:** manual read-only code review; no scans/tests run; line numbers approximate.

**Status terms:** "Confirmed" = visible in code; "Potential" = depends on runtime behaviour not run; "Policy decision" = docs leave intended behaviour undefined or marked [ASSUMPTION]/[PROPOSED].

No Critical or High vulnerabilities found.

## Summary

| ID | Severity | Title | Status |
| -- | -------- | ----- | ------ |
| SEC-01 | Medium | No login throttling or lockout on /auth/login | Confirmed gap; policy decision (FR-AUTH-08 only [PROPOSED]) |
| SEC-02 | Medium | No ownership model: any Tester can edit/transition/reassign any record | Policy decision (architecture.md §6 [ASSUMPTION]) |
| SEC-03 | Low | Last-admin guard has check-then-act race | Confirmed (static); race not exercised |
| SEC-04 | Low | CSV exports load full result set into memory | Confirmed |
| SEC-05 | Low | Unbounded integer path/query params may cause 500s | Potential (not executed) |
| SEC-06 | Low | Session hygiene: DB write per request, purge only on login, no session cap | Confirmed |
| SEC-07 | Low | No audit trail | Policy decision ([PROPOSED]) |
| SEC-08 | Low | Missing hardening headers; token/export responses cacheable | Confirmed |
| SEC-09 | Low | Password policy length-only; new password may equal current | Confirmed; policy decision |
| SEC-10 | Low | CSV neutralisation incomplete as hardening | Confirmed (minor) |
| SEC-11 | Info | CORS origin not validated; localhost default | Potential misconfiguration |
| SEC-12 | Info | SQLite WAL/SHM files not gitignored | Confirmed |

## Findings

### SEC-01 (Medium) No login throttling or lockout
- **Status:** confirmed gap; policy decision (FR-AUTH-08 and API spec 429 tagged [PROPOSED], requirements.md, api-specification.md:26,175).
- **Location:** backend/app/services/auth.py:28-52 (login); backend/app/routers/auth.py:13-16; backend/app/main.py (no limiter).
- **Evidence:** login() always performs Argon2 verify (or dummy_verify) for any username, no failure counter; nothing in main.py/deps.py/router limits attempts; password capped at 128 chars (schemas/__init__.py LoginRequest) limits payload size not attempts.
- **Impact:** unlimited online password guessing incl. Admin; Argon2 is CPU/memory heavy so unauthenticated flood can exhaust resources.
- **Fix:** per-username and per-IP throttling with backoff returning 429 (app-level limiter or reverse proxy); keep generic error; decide whether to promote FR-AUTH-08 to committed.

### SEC-02 (Medium) No resource ownership model
- **Status:** policy decision, flagged explicitly; architecture.md §6 only says "[ASSUMPTION] Testers may edit records created by others (small trusted team)". Not treated as definitive IDOR.
- **Location:** routers/requirements.py (PATCH, PUT, DELETE on links); routers/test_cases.py (PATCH); routers/defects.py (PATCH, /transition); services/defects.py (update, transition); created_by/reported_by columns in schema.sql.
- **Evidence:** endpoints require only AnyUser; services call _require(id) and never compare created_by/reported_by to user.id; ownership columns stored/returned but never enforced. Any authenticated Tester can modify/retire any requirement, deprecate any test case, reassign any defect, move any defect through lifecycle, link/unlink any requirement/test case, read every execution and defect, export all data.
- **Impact:** compromised/malicious Tester can tamper with traceability data it did not create; only creator ID attributable and no audit log (SEC-07). RBAC matrix otherwise correct.
- **Fix:** decide policy and record in architecture.md §6; if ownership matters enforce owner-or-Admin for update/transition/link-unlink, owner-or-assignee for defects; otherwise promote assumption to accepted risk.
- **Checked, not a concern:** user resources Admin-only (router-level require_role("Admin") on routers/users.py); /auth/me and /auth/change-password act only on session user; executor of an execution comes from session not request body (services/executions.py create).

### SEC-03 (Low) Last-active-Admin guard is racy
- **Status:** confirmed in code; race not exercised.
- **Location:** backend/app/services/users.py update (~lines 50-72); db.py connect.
- **Evidence:** count_active_admins() runs before and outside `with transaction(conn)`, UPDATE afterwards; sqlite3 default isolation so check and write not atomic.
- **Impact:** two concurrent Admin requests (e.g. each demoting/deactivating the other) could both pass and leave zero active Admins, violating FR-AUTH-07; recovery via `app.cli create-admin`.
- **Fix:** run check and update in one BEGIN IMMEDIATE transaction, or enforce in the UPDATE itself (conditional UPDATE ... WHERE (SELECT COUNT(*) ...) > 1).

### SEC-04 (Low) Exports not streamed from the database
- **Status:** confirmed.
- **Location:** services/exports.py (ALL = -1); repositories/common.py fetch_page (.fetchall()); repositories/requirements.py traceability_rows; routers/exports.py.
- **Evidence:** each export fetches every matching row with fetchall(); only CSV text generation incremental, so StreamingResponse does not bound memory.
- **Impact:** any authenticated user can repeatedly request full exports and consume memory/CPU without rate limiting; bounded by NFR-PERF-01 target (~10k records).
- **Fix:** iterate with cursor (fetchmany) or paginate internally; optionally row cap and rate limit.

### SEC-05 (Low, potential) Unbounded integers in path/query params
- **Status:** potential; not run.
- **Location:** path params user_id, req_id, tc_id, exec_id, defect_id in routers; query params declared ge=1 with no upper bound (executed_by, assigned_to, execution_id, requirement_id, test_case_id); requirement_ids items in schemas/__init__.py.
- **Evidence:** no `le` bound; Python sqlite3 raises OverflowError binding integers > 64 bits.
- **Impact:** likely 500; generic handler in errors.py returns "Internal server error" without leaking, logs only exception type; framework may log traceback; confirm with a test.
- **Fix:** add le=2**63-1 to ID types (Path/Query).

### SEC-06 (Low) Session lifecycle hygiene
- **Status:** confirmed.
- **Location:** services/auth.py authenticate (~55-63), login; repositories/sessions.py (touch, purge_expired).
- **Evidence:** every authenticated request commits a write (touch) to single-writer SQLite; expired sessions purged only on login; no concurrent-session cap; last_used_at recorded but unused for idle timeout.
- **Impact:** write contention/"database is locked" under read-heavy load; session rows accumulate; no idle timeout.
- **Fix:** throttle touch (only if older than 1-5 min); cap sessions per user; decide idle timeout; purge on schedule or sampled requests.
- **Correct as implemented:** only SHA-256 token hash stored, token 256-bit random; expiry, revocation and is_active checked each request; logout, deactivation, role change, password change and reset revoke sessions.

### SEC-07 (Low) No audit trail
- **Status:** policy decision (audit log [PROPOSED] in requirements.md §6).
- **Location:** whole backend (no audit table in schema.sql; only logger call errors.py:86).
- **Evidence:** deletes, role changes, password resets, session revocations, failed logins not recorded.
- **Impact:** no forensic trail; compounds SEC-01/SEC-02.
- **Fix:** append-only audit table or structured security logging (actor, action, target, time); never log tokens/passwords.

### SEC-08 (Low) Caching and security headers
- **Status:** confirmed.
- **Location:** main.py; routers/auth.py login; routers/exports.py _csv.
- **Evidence:** login response contains access_token with no Cache-Control: no-store; CSV exports have no cache headers; no X-Content-Type-Options etc.; docs assume HTTPS but app doesn't enforce.
- **Impact:** possible caching of token/report data; transport security depends on deployment.
- **Fix:** middleware setting Cache-Control: no-store on auth and export responses plus X-Content-Type-Options: nosniff; terminate TLS at proxy and set HSTS there.

### SEC-09 (Low) Password policy is length-only
- **Status:** confirmed; stronger policy is a policy decision.
- **Location:** schemas/__init__.py NewPassword (min 12, max 128); services/auth.py change_password; cli.py cmd_create_admin.
- **Evidence:** no common/breached password check; new password can equal current; admin reset needs no extra confirmation.
- **Impact:** weak 12-char passwords accepted; with SEC-01 raises guessing risk.
- **Fix:** reject common passwords and reuse of current password per NIST 800-63B; document intended policy.

### SEC-10 (Low) CSV neutralisation hardening
- **Status:** confirmed, minor; core protection present.
- **Location:** services/exports.py _DANGEROUS and neutralise (~13-22).
- **Evidence:** cells starting with = + - @ \t \r are prefixed with '; covers all FR-EXP-02 characters; leading \n and leading whitespace before a formula character not covered; headers fixed so not attacker-controlled.
- **Impact:** minimal; mainstream spreadsheets don't evaluate after leading whitespace; defence in depth only.
- **Fix:** optionally strip leading whitespace/control chars before checking and add \n.
- **Not applicable:** no CSV import exists, so import-side CSV injection not assessed.

### SEC-11 (Info) CORS origin not validated
- **Status:** potential misconfiguration.
- **Location:** main.py:13-18, config.py.
- **Evidence:** single configured origin, methods/headers allow-listed (Authorization, Content-Type), allow_credentials not enabled (appropriate for bearer tokens); TESTPILOT_CORS_ORIGIN not validated, default http://localhost:5173.
- **Impact:** `*` or localhost default in production insecure; token auth limits exposure.
- **Fix:** validate explicit origin, reject `*`, document production must set it.

### SEC-12 (Info) SQLite WAL/SHM not gitignored
- **Status:** confirmed.
- **Location:** .gitignore:22.
- **Evidence:** has *.db; db.py sets PRAGMA journal_mode = WAL creating *.db-wal and *.db-shm which don't match.
- **Impact:** DB content (session token hashes, user hashes) could be accidentally committed.
- **Fix:** add *.db-wal, *.db-shm, *.db-journal to .gitignore.

## Areas reviewed with no issues

- **SQL injection:** all values bound with ? placeholders; interpolated fragments are code-controlled (table/column/order names in common.fetch_page, IN (?,?,...) list in existing_requirement_ids); update_row filters columns via per-repository allow-lists; dashboard.group_counts allow-lists its column; LIKE wildcards escaped via like_pattern with ESCAPE; no user-controlled sort/column parameter (meets NFR-SEC-01).
- **Password storage:** Argon2id defaults, non-raising verify, rehash on login, dummy verification for unknown users, same login response for unknown/wrong/inactive (invalid_credentials).
- **Token handling:** secrets.token_urlsafe(32), only SHA-256 hash persisted, raw token returned once, no token/password in logs (only exception type name, errors.py:86).
- **AuthN/RBAC:** every router except /health and /auth/login uses AnyUser or AdminUser (auth, users, requirements, test_cases, executions, defects, dashboard, exports checked); deletes Admin-only per architecture.md §6; users router Admin-only.
- **Mass assignment:** all request models extra="forbid".
- **Data exposure:** users_repo.public_user and PUBLIC_COLUMNS exclude password_hash; uniform error envelope; validation details only loc/msg/type; generic 500.
- **CORS:** single origin, restricted methods/headers, no credentials.
- **Bootstrap credentials:** none hardcoded; create-admin CLI reads env and refuses if unset; .env.example empty placeholders; .env/.env.*/*.db gitignored.
- **Input validation:** Pydantic length/enum/pattern constraints, limit ≤ 100, enum/ge=1 filters, invalid dates rejected with 422.
- **Referential integrity:** FKs enforced per connection, ON DELETE RESTRICT on history parents, assigned_to validated as active user.
- **Defect lifecycle:** transitions validated against allow-list.
- **CSV export:** neutralise applied to every data cell in all five exports; static filenames.
- **Dependencies:** requirements.txt bounded ranges, no known-vulnerable pins identified without advisory scan.
- **backend/agent_probe.py:** pure computation demo, no I/O.

## Overall assessment

Backend implements most documented security design faithfully (Argon2id, hashed opaque session tokens, parameterised SQL, server-side RBAC, session revocation, CSV formula neutralisation, non-leaking errors). Most material gaps: SEC-01 (no brute-force/DoS control on login), SEC-02 (no defined ownership policy), SEC-03 (race breaking last-Admin invariant). Rest are hardening or documented-as-proposed features.

## Review limitations

Static only; nothing executed; no tests run; no dependency scanners (SEC-05 needs runtime confirmation). Did not read backend/tests/, docs/test-strategy.md, frontend, automation/, mcp-servers/, or deployment/proxy configuration (TLS, headers, proxy rate limiting unknown). Dependency CVEs not assessed. api-specification.md and database-schema.md only searched for security terms; architecture.md and requirements.md read in full.

## Unresolved risks and decisions needed

1. Decide whether FR-AUTH-08 login throttling is committed (SEC-01).
2. Decide whether Testers may modify records they don't own; update architecture.md §6 (SEC-02).
3. Decide whether an audit log is committed (SEC-07), and whether idle session timeout and session cap are required (SEC-06).
4. Define password policy beyond length (SEC-09).
5. Confirm deployment TLS, header and proxy rate-limit posture (SEC-08, SEC-11).
