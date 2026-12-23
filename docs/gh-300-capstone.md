# TestPilot — GitHub Copilot GH-300 Capstone

**Project:** TestPilot — AI-assisted test management and quality assurance platform  
**Repository:** [Manya204/testpilot-capstone](https://github.com/Manya204/testpilot-capstone)  
**Verification date:** 23 December 2026  
**Scope:** Local MVP, AI-assisted development lifecycle, automated verification and GitHub Actions CI.  
**Tracking issue:** [#11 — Prepare GH-300 capstone evidence](https://github.com/Manya204/testpilot-capstone/issues/11)

## 1. Objective and outcome

TestPilot demonstrates how GitHub Copilot can support a structured software development lifecycle rather than only generate code from a single prompt. The implementation combines repository instructions, specialized agents, Orchestrator delegation, Model Context Protocol (MCP), reusable prompts, skills, hooks, human approvals, testing, security review and GitHub pull requests.

The working application enables an Admin or Tester to manage requirements, linked test cases, execution results, defects and reports. It is a test management platform: recording an execution does not itself run tests against arbitrary external applications. Separate Playwright and Pytest suites verify TestPilot.

The local MVP was exercised in a browser. The final reported local results were **333 backend tests, 131 frontend tests and 29 E2E tests passed (493 total)**, plus 9 backend subtests. Type checking, frontend build and npm dependency audit passed. The feature-branch and PR CI checks were successful, and PR #18 was merged. This is not a claim of production deployment or certification of zero security risk.

## 2. System architecture

```mermaid
flowchart LR
    U[User browser] --> F[React / TypeScript / Vite :5173]
    F -->|HTTP JSON and Bearer token locally| B[FastAPI / Uvicorn :8000]
    B --> S[Business services and validation]
    S --> R[Repository / parameterized SQL]
    R --> D[(SQLite backend/testpilot.db)]
    PT[Pytest backend] --> B
    PW[Playwright E2E isolated stack] --> F
```

| Layer | Technology and responsibility |
|---|---|
| Frontend | React, TypeScript, Vite; forms, navigation, reports, dashboard and role-sensitive UI |
| Backend | FastAPI, Uvicorn; REST APIs, business logic, validation and authorization |
| Database | SQLite with foreign keys; requirements, test cases, execution history, defects, users and authentication sessions |
| Test automation | Pytest; Vitest and React Testing Library; Python Playwright + Chromium |
| Delivery | Git feature branches, pull requests and GitHub Actions |

The database is a local file, not a separate database service. The browser communicates with the API; the API owns storage and authoritative access control. Local development uses loopback HTTP, not production TLS.

Design references: [Requirements](requirements.md), [Architecture](architecture.md), [API specification](api-specification.md), [Database schema](database-schema.md), [Frontend implementation](frontend.md) and [Test strategy](test-strategy.md). Some original design-only statements describe the historical planning phase, not the final implementation status.

## 3. Application functionality and manual demonstration

| Module | Demonstrated behavior |
|---|---|
| Authentication | Admin login, invalid-credential rejection and logout; no public registration by design |
| Users | Admin-managed account creation; Tester role restrictions |
| Requirements | Create and list REQ-001: User Authentication |
| Test cases | TC-001 valid login and TC-002 invalid login, both linked to REQ-001 |
| Executions | Record the observed results of both authentication tests as Pass |
| Defects | Open a low-severity usability defect for excessive header height |
| Dashboard | 1 requirement, 2 test cases, 2 executions, 1 open defect, 100% requirement coverage and 100% pass rate for the two recorded cases |
| Reports | Export CSV data and inspect the resulting records |
| Account | Account and password-management workflows supported; see automated coverage |

A negative test passes when the expected rejection is observed. The 100% dashboard value refers only to the two recorded demo cases, not overall test quality or defect absence. Automated suites use isolated synthetic data and a separate temporary SQLite database.

## 4. Copilot capability-to-evidence matrix

| Capability | Practical implementation | Repository evidence |
|---|---|---|
| Repository instructions and context engineering | Define project-wide coding, safety and quality conventions | [Copilot instructions](../.github/copilot-instructions.md), [AGENTS.md](../AGENTS.md), [PR #12](https://github.com/Manya204/testpilot-capstone/pull/12) |
| Path-specific instructions | Separate backend, frontend, documentation and testing conventions | [Instructions directory](../.github/instructions), PR #12 |
| Custom agents | Seven agents with domain responsibilities and scoped tool permissions | [Agent definitions](../.github/agents), [PR #13](https://github.com/Manya204/testpilot-capstone/pull/13) |
| Agent orchestration | Invoke Architect and QA as actual subagents; consolidate findings and report failures accurately | [Orchestrator agent](../.github/agents/orchestrator.agent.md), [MCP integration](mcp-integration.md), PRs #13–14 |
| GitHub MCP | Read repository issues; Architect identified missing acceptance criteria from issue #5 | [MCP configuration](../.github/mcp.json), [PR #14](https://github.com/Manya204/testpilot-capstone/pull/14) |
| Playwright MCP | Browser navigation, accessibility snapshots, input, click, success assertion and screenshot on a local fixture | [MCP demo fixture](../automation/mcp-demo/index.html), [MCP integration](mcp-integration.md), PR #14 |
| Custom MCP server | Implement read-only tools, resource, reusable prompt and protocol smoke test | [TestPilot MCP](../mcp-servers/testpilot-mcp), PR #14 |
| Reusable prompt files | Issue-based requirement analysis with explicit constraints | [Prompt file](../.github/prompts/analyze-requirement.prompt.md), [PR #15](https://github.com/Manya204/testpilot-capstone/pull/15) |
| Agent skills | Repository-specific requirement analysis workflow | [SKILL.md](../.github/skills/requirement-analysis/SKILL.md), PR #15 |
| Hooks | Session/tool-event logging and a scoped pre-tool policy guard | [Hooks directory](../.github/hooks), PR #15 |
| Copilot development workflow | Plan, implement, delegate review, fix findings and obtain human approval | [PR #16](https://github.com/Manya204/testpilot-capstone/pull/16), [PR #17](https://github.com/Manya204/testpilot-capstone/pull/17), [PR #18](https://github.com/Manya204/testpilot-capstone/pull/18) |
| AI-assisted review and debugging | Security and QA reviews, regression tests, import-path, database, CORS, TypeScript and dependency fixes | [Security review](security-review.md), [Frontend QA](frontend-qa-review.md), [Frontend security](frontend-security-review.md), PRs #17–18 |
| Human oversight and responsible AI | Explicit approvals; synthetic data; reject invented evidence; avoid committed secrets; manually verify actual test outcomes | [AGENTS.md](../AGENTS.md), [Security review](security-review.md), this report |
| Delivery quality gates | Push/PR-triggered build, testing, audit and artifact generation | [CI workflow](../.github/workflows/ci.yml), [Actions runs](https://github.com/Manya204/testpilot-capstone/actions), PR #18 |

This matrix documents practical demonstrations; it does not assert that every official examination topic or Copilot product feature was exercised.

### Specialized agents

| Agent | Responsibility |
|---|---|
| Architect | Requirements, acceptance criteria, architecture and API design; scoped GitHub issue reading |
| Developer | Backend/frontend implementation and remediation |
| QA | Test design, regression tests, E2E verification and scoped TestPilot MCP reads |
| Security | Read-only security and code review |
| DevOps | CI/CD and operational workflow design (agent definition; final CI implemented manually after quota exhaustion) |
| Documentation | Maintain runbooks and project documentation |
| Orchestrator | Delegate to specialists, consolidate real outputs and surface blockers or approval needs |

The actual successful Architect subagent call retrieved issue #5 with `github-mcp-server-issue_read`. QA called the custom TestPilot execution-summary, failed-test and pending-test tools. An earlier Architect attempt was blocked by tool permissions; after correcting the exposed tool names, issue retrieval succeeded. This is useful evidence that subagent tool access needs explicit configuration and validation.

### Prompt and governance examples

- Requirement analysis: read a real issue, identify missing acceptance criteria, separate assumptions from facts, propose an implementation plan and request approval before changes.
- Development and QA: preserve existing assertions, add regression tests for confirmed defects and report commands actually executed.
- Security review: inspect source files without changing them, identify impact and severity and request a human decision for unresolved policy assumptions.
- Approval controls: do not commit, push, merge, deploy or perform destructive operations without explicit authorization. The hook guard is limited in scope and does not substitute for GitHub branch protections or human review.

## 5. MCP implementation and verification

### GitHub MCP

- Repository issue reads were demonstrated against the public capstone repository: issue #5 (architecture) and issue #1 (Copilot instructions), plus a list of open issues.
- Private-repository PAT access returned 404 during attempted configuration; successful public issue retrieval does not establish private access. The successful built-in server call is distinct from the personal PAT server.
- Tokens are not included in this report. Repository configuration references an environment variable rather than a literal token.

### Playwright MCP

A local synthetic browser fixture was opened, inspected using accessibility snapshots, filled with `Login Validation`, submitted and checked for the success text `Test case created: Login Validation`. A screenshot was captured and the seven functional checks passed. One browser-console error was reported but not inspected in that session; it did not invalidate the stated functional observations. That demonstration is separate from the later automated application E2E suite.

### Custom TestPilot MCP

| Protocol component | Name |
|---|---|
| Tool | `get_test_cases` |
| Tool | `get_failed_test_cases` |
| Tool | `get_execution_summary` |
| Resource | `testpilot://test-cases` |
| Prompt | `quality_review` |

The local Python FastMCP server reads `test_data.json` and communicates over stdio. Its smoke test passed tool discovery, tool execution, resource retrieval and prompt retrieval. It was registered under `testpilot` in the local Copilot CLI user configuration and invoked by the QA agent.

| Synthetic dataset metric | Value |
|---|---:|
| Total | 5 |
| Passed | 3 |
| Failed | 1 |
| Pending | 1 |
| Executed | 4 |
| Pass rate (executed only) | 75% |

**The data is synthetic and static, not actual TestPilot application executions.** The server is not connected to the application's SQLite database. User-scope registration is not automatically restored by cloning the repository; the smoke test establishes protocol behavior, not exhaustive data correctness. See [MCP integration](mcp-integration.md) for configuration, commands, permissions and limitations.

## 6. Issue and pull-request history

| PR | Work delivered |
|---|---|
| [#12](https://github.com/Manya204/testpilot-capstone/pull/12) | Copilot custom instructions and context engineering |
| [#13](https://github.com/Manya204/testpilot-capstone/pull/13) | Custom agents and orchestration |
| [#14](https://github.com/Manya204/testpilot-capstone/pull/14) | MCP integration and protocol demonstration |
| [#15](https://github.com/Manya204/testpilot-capstone/pull/15) | Reusable AI workflows: prompts, skills and hooks |
| [#16](https://github.com/Manya204/testpilot-capstone/pull/16) | Application architecture and planning |
| [#17](https://github.com/Manya204/testpilot-capstone/pull/17) | Backend services and security remediation |
| [#18](https://github.com/Manya204/testpilot-capstone/pull/18) | Frontend, integration fixes, E2E automation and CI |

All seven PRs above were reported merged. [Issue #9](https://github.com/Manya204/testpilot-capstone/issues/9) tracks review, [#10](https://github.com/Manya204/testpilot-capstone/issues/10) tracks build/testing/validation CI (closure confirmed), and [#11](https://github.com/Manya204/testpilot-capstone/issues/11) tracks this evidence package. The issue list is the authoritative source for final closure state.

## 7. Troubleshooting and lessons learned

| Observed issue | Diagnosis and resolution |
|---|---|
| Enterprise-managed account could not create repository | Used personal GitHub repository and licensed Copilot account separately; obeyed enterprise access restrictions |
| GitHub MCP 404 and missing issue-reading tools | Identified authentication/tool availability limitations; successful public reads and scoped tool correction demonstrated |
| Disabled approval option in complex PowerShell review | Changed workflow to review smaller actions or execute approved commands manually; did not bypass safety checks |
| `ModuleNotFoundError: No module named 'app'` | Run Uvicorn with `app.main:app --app-dir backend` |
| Port 8000 already allocated (WinError 10048) | Identified existing Python process; reused or intentionally restarted the correct backend instead of launching duplicates |
| Missing `VITE_API_BASE_URL` | Set frontend `.env.local` from its example and restart Vite |
| CORS preflight 400 | Second Vite server moved to 5174 while 5173 was allowed; pin strict port and keep explicit origins |
| Login returned 500 from incorrect database path | Resolve relative DB paths against `backend/` regardless of launch directory; CLI and API must use same DB |
| TypeScript unknown-error errors and Blob test failure | Correct type narrowing and compatibility of download test in the browser-like test environment |
| npm audit findings in development dependencies | Approved compatible upgrades; reran tests, typecheck, build and npm audit; final audit reported zero findings |
| Copilot monthly quota exhausted | Completed local verification, CI configuration and repository delivery manually; did not report an unobserved agent result as successful |

## 8. Final verification (23 December 2026)

| Suite/check | Result | Evidence |
|---|---|---|
| Backend Pytest | 333 passed, 9 subtests passed, 1 warning | Reported terminal output; `backend/tests/` |
| Frontend Vitest | 131 passed across 7 files | Reported terminal output; `frontend/src/` |
| TypeScript typecheck | Passed | `npm run typecheck` |
| Production frontend build | Passed (Vite 8.4.5) | `npm run build` |
| npm audit | 0 vulnerabilities reported | `npm audit` |
| Browser E2E | 29 passed, 1 warning, Chromium | `automation/e2e/`; local `evidence/e2e/junit.xml` |
| CI on push and PR | Two successful checks, no failures or pending checks | [GitHub Actions](https://github.com/Manya204/testpilot-capstone/actions), [PR #18](https://github.com/Manya204/testpilot-capstone/pull/18) |
| **Total test cases** | **493 passed; 0 failed** | 333 + 131 + 29; backend subtests counted separately |

The earlier [test execution report](test-execution-results.md) documents the **22 December** run (312 backend, 131 frontend and 26 E2E, including historical development-dependency audit findings). The newer results above were supplied on 23 December after remediation and upgrades; the older report should be retained as historical evidence rather than silently misrepresented as current. Python warnings concerned Starlette TestClient/httpx and pytest fixture deprecation. They were non-blocking in these runs.

## 9. Reproduce the demo locally

Use Windows PowerShell and the repository root. Python 3.14 and Node.js 24 match the verified local environment. Follow [README](../README.md) for first-time database initialization and Admin bootstrap using a newly chosen local password (never commit credentials). Use the same DB path for CLI and server.

```powershell
# Create .venv first if needed; install dependencies.
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pip install -r automation/requirements.txt
cd frontend
npm ci
# If .env.local is absent:
Copy-Item .env.example .env.local
cd ..
```

After initialization, start these in separate terminals only if those ports are free:

```powershell
# Terminal 1, repo root
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```powershell
# Terminal 2, repo root
cd frontend
npm run dev
```

Browse to `http://localhost:5173`; Swagger: `http://127.0.0.1:8000/docs`. Sign in using a local Admin, not corporate or GitHub credentials.

```powershell
# Terminal 3, repo root: automated verification
.\.venv\Scripts\python.exe -m pytest backend/tests -q
cd frontend
npm run typecheck
npm test
npm run build
npm audit
cd ..
.\.venv\Scripts\python.exe -m playwright install chromium
cd automation/e2e
New-Item -ItemType Directory -Force ../../evidence/e2e | Out-Null
..\..\.venv\Scripts\python.exe -m pytest -v --junitxml=../../evidence/e2e/junit.xml
cd ../..
```

The E2E fixture starts isolated backend and frontend processes (preferring distinct ports 8100 and 5273), a temporary database and synthetic credentials; it does not use the live demo DB. A fresh clone needs the dependencies and browser installation before execution.

## 10. Security, responsible AI and limitations

- Argon2 password hashing, hashed session tokens at rest, revocable/expiring sessions, server-side RBAC, input validation, explicit CORS, login throttling and regression tests are implemented. No public sign-up creates Admin accounts.
- The final Security agent review reported no High/Critical findings. This is a scoped static review, not independent penetration testing. The npm audit result applies to frontend dependencies at the time of the run, not to all application or infrastructure vulnerabilities.
- Documented limitations include session idle/maximum lifetime and concurrent-session policy, token storage in sessionStorage, lack of CSP/security headers, CSV memory usage, and shared Tester record ownership assumptions. See [security review](security-review.md) and [frontend security review](frontend-security-review.md).
- The GitHub Actions job builds and verifies the app; it does not deploy an HTTPS production environment. Docker, production TLS, cloud hosting, multi-tenant isolation and production-scale operations are outside the validated MVP.
- No separate GitHub cloud coding-agent or dedicated Copilot PR-review run was verified during final delivery. The Security custom agent review and manual PR review are distinct. Additional tool migration is future work.
- Never publish PATs, real account passwords, session tokens, local database files, raw transcripts or screenshots containing corporate information. Approvals, issue history, review reports and synthetic test artifacts are more appropriate evidence.

## 11. Screenshot and evidence index

The listed E2E filenames were generated in the local evidence folder. The relative links below resolve **after the project owner has visually inspected these selected screenshots, confirmed they contain only synthetic/non-sensitive data and committed them**. Raw execution logs and the complete local database are deliberately excluded. If a screenshot is not safe to publish, keep it local and remove its embedded link or create a sanitized replacement.

### Authentication and RBAC

![Admin dashboard during isolated browser test](../evidence/e2e/screenshots/auth-02-dashboard-admin.png)

![Tester navigation without Admin-only Users page](../evidence/e2e/screenshots/rbac-04-tester-nav-without-users.png)

### Requirement-to-defect lifecycle

![Requirement creation](../evidence/e2e/screenshots/wf-02-requirement-created.png)

![Linked test case creation](../evidence/e2e/screenshots/wf-03-test-case-created.png)

![Test execution recorded](../evidence/e2e/screenshots/wf-04-execution-recorded.png)

![Defect resolution](../evidence/e2e/screenshots/wf-06-defect-resolved.png)

### Additional Copilot demonstration evidence (capture or attach sanitized copies before submission)

| Evidence | What to demonstrate |
|---|---|
| Custom agents and instructions | Agent list and role selection, repository/path instruction files, PRs #12–13 |
| Actual multi-agent delegation | Orchestrator invoking Architect/QA and reporting actual tools/results |
| GitHub MCP | `issue_read` retrieving issue #5 and identifying missing acceptance criteria |
| Playwright MCP | Local fixture success and tool trace (not credentials) |
| Custom MCP | Smoke-test four PASS lines and 75% synthetic summary with label |
| Reusable AI features | Prompt, SKILL.md and hook configuration, PR #15 |
| CI | Successful GitHub Actions run and PR checks in the repository |

For the live demonstration, use the existing agent/session evidence if permitted, repository files and PR history, the sanitized E2E screenshots and the successful CI page. Do not manufacture agent output or retrospective screenshots that purport to be real tool calls.


**Conclusion:** TestPilot demonstrates a working AI-assisted software development lifecycle with reproducible application validation and explicit human oversight. The full capstone evidence combines source-controlled configurations and issue/PR history with verified test outcomes and reviewed, sanitized demonstration screenshots.
