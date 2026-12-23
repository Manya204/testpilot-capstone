# TestPilot MVP — Test Strategy

- **Source:** GitHub Issue #5
- **Status:** Planned strategy. **No tests exist and no results have been produced.** Commands below are intended and unverified until tooling is added.
- Tags: **[ASSUMPTION]**, **[PROPOSED]**.

## 1. Objectives

Verify every requirement in [requirements.md](requirements.md) with traceable tests, focusing on security (auth, RBAC, SQL safety), data integrity (FKs, traceability) and the main user journeys. Use synthetic data only.

## 2. Test levels

| Level | Tool | Location | Scope |
|-------|------|----------|-------|
| Unit | Pytest | `backend/tests/` | Hashing, token logic, transition rules, metric calculations, CSV sanitiser |
| API / integration | Pytest + FastAPI `TestClient` | `automation/api/` [ASSUMPTION] | Endpoints against a temporary SQLite DB per test/session |
| Database | Pytest | `backend/tests/` | FK enforcement, CHECK constraints, cascade/restrict behaviour |
| E2E / UI | Playwright | `automation/e2e/` | Browser journeys against running backend + frontend |
| Frontend component | Vitest + React Testing Library (approved for issue #7) | `frontend/src/**/*.test.ts(x)` | Auth, RBAC navigation, validation, error handling, key pages, CSV export; `fetch` stubbed in tests only. Written, **not yet executed** |

## 3. Environments and data

- Each test uses a fresh temp SQLite file (`tmp_path`); never the dev DB.
- Fixtures create an Admin and a Tester from generated, random passwords at runtime; none are committed.
- Seed data is synthetic (e.g. "REQ: user can log in").
- `.env.example` contains placeholders only.

## 4. Traceability: requirement → tests

| Requirement | Key test scenarios | Level |
|-------------|-------------------|-------|
| FR-AUTH-01 | valid login; wrong password; unknown user gives same 401 body | API |
| FR-AUTH-02 | stored hash starts `$argon2id$`; no plaintext in DB; verify ok/fail | Unit, DB |
| FR-AUTH-03 | expired session → 401 (set `expires_at` in past) | API |
| FR-AUTH-04 | logout revokes; deactivated user's token fails; Admin revoke | API |
| FR-AUTH-05 | every endpoint × role parametrized against RBAC matrix | API |
| FR-AUTH-06 | repo scan: no secrets/default creds; bootstrap fails without env | Unit |
| FR-AUTH-07 | cannot remove last active Admin | API |
| FR-REQ-01..05 | CRUD, filters, link duplicate, delete blocked, coverage | API |
| FR-TC-01..04 | CRUD, filters, untraced flag, delete blocked by executions | API |
| FR-EXE-01..04 | create, immutability (no PATCH → 405), filters, traceability | API |
| FR-DEF-01..05 | create, valid/invalid transitions, assignment to inactive user, trace | Unit, API |
| FR-DASH-01..05 | metrics on known fixture; empty DB; latest-execution rule | Unit, API, E2E |
| FR-EXP-01..03 | headers, content, CSV injection, auth required | API |
| NFR-SEC-01 | SQL injection payloads in filters/`q`/login do not alter results; static check for string-built SQL | API, static |
| NFR-SEC-02 | inserting row with bad FK raises `IntegrityError` | DB |
| NFR-SEC-03 | DB holds SHA-256 hash, not token | DB |
| NFR-TRC-01 | cannot delete test case with executions; links consistent | DB |

Each test should reference its requirement ID (e.g. via a pytest marker `@pytest.mark.req("FR-AUTH-03")`) [PROPOSED] so a coverage report can be generated.

## 5. Playwright E2E journeys (planned)

1. Login as Tester → reach dashboard; invalid login shows error.
2. Tester creates requirement → test case linked → records Fail execution → raises defect → dashboard reflects counts.
3. Tester cannot see/open Users page; Admin can create a user.
4. Logout then browser Back cannot reach protected data.
5. CSV export downloads a file with expected header.

Use role/label selectors; credentials injected from environment variables at run time.

## 6. Security testing

- RBAC matrix: 100% of endpoints exercised for unauthenticated, Tester, Admin.
- Session: expired, revoked, tampered, missing token.
- Injection: SQL payloads (`' OR 1=1 --`), CSV formula payloads.
- Information disclosure: responses never contain `password_hash` or token hashes; error messages generic.
- Dependency audit (`pip-audit`, `npm audit`) [PROPOSED] in CI.

## 7. Intended commands (unverified until code exists)

```bash
# backend + API tests
python -m venv .venv && .venv\Scripts\activate
pip install -r backend/requirements.txt -r automation/requirements.txt
pytest backend/tests automation/api

# E2E
cd frontend && npm install && npm run dev      # terminal 1
uvicorn app.main:app --reload                   # terminal 2 (from backend/)
cd automation && pytest e2e                     # Playwright via pytest-playwright [ASSUMPTION]
playwright install chromium
```

## 8. Entry / exit criteria

**Entry:** schema and endpoint contract approved; test DB fixture available.
**Exit (definition of done):**
- All acceptance criteria have at least one passing test.
- No open Critical/High defects.
- RBAC matrix fully covered.
- Test results recorded from real runs only (never fabricated) under `evidence/`.
- Documentation updated; limitations documented.

## 9. Risks and limitations

- Argon2id hashing is slow in tests; use reduced cost parameters in the test configuration only.
- E2E flakiness; mitigate with auto-waiting and isolated data.
- Coverage thresholds not yet defined [ASSUMPTION: ≥80% backend line coverage].
- CI integration deferred to the CI/CD phase.
