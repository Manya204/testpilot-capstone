# TestPilot

TestPilot is an AI-assisted Quality Engineering and Test Management Platform designed to help software teams plan, generate, execute, manage, and analyze tests. It combines modern test automation practices with GitHub Copilot capabilities and responsible AI workflows.

This repository is a GitHub Copilot GH-300 capstone project demonstrating how AI-assisted development tools can improve the quality and efficiency of software engineering.

## Project Objective

The objective of TestPilot is to provide a centralized environment for managing the software testing lifecycle. The platform aims to help teams:

- Organize test plans, test cases, test suites, and test results
- Generate and maintain automated tests with AI assistance
- Run browser and API tests and collect actionable results
- Improve test coverage and debugging workflows
- Adopt traceable, reproducible, and responsible AI practices

## Proposed Features

The following features are planned and may not yet be implemented:

- AI-assisted test case and test plan generation
- Test suite organization and management
- React-based test dashboard
- FastAPI backend with REST endpoints
- SQLite persistence
- Pytest-based API and unit test support
- Playwright browser and end-to-end test support
- Test execution history and reporting
- Failure analysis and suggested debugging steps
- Requirement-to-test traceability
- Code review and quality insights
- Configurable AI agent workflows
- GitHub Actions CI/CD integration
- Copilot CLI-based development workflows
- Cloud coding agent integrations
- GitHub, Playwright, and custom MCP server integrations

## Technology Stack

- **Frontend:** React
- **Backend:** Python FastAPI
- **Database:** SQLite
- **API and Unit Testing:** Pytest
- **Browser and End-to-End Testing:** Playwright
- **AI-Assisted Development:** GitHub Copilot
- **Automation and CI/CD:** GitHub Actions

## Development Roadmap

### Phase 1: Foundation

- Define the application architecture and data model
- Set up the React frontend and FastAPI backend
- Configure SQLite
- Create the initial project structure and development documentation

### Phase 2: Test Management

- Add test plan, test suite, and test case management
- Implement test execution records and result reporting
- Build core API endpoints
- Create the initial user interface

### Phase 3: AI-Assisted Quality Engineering

- Explore AI-generated test plans and test cases
- Add failure diagnosis and debugging recommendations
- Integrate Playwright and Pytest workflows
- Introduce MCP-based and custom agent integrations

### Phase 4: Automation and CI/CD

- Configure GitHub Actions workflows
- Automate unit, API, and browser testing
- Add deployment and quality gates
- Improve reporting and traceability

### Phase 5: Collaboration and Responsible AI

- Strengthen code review workflows
- Document AI usage and limitations
- Apply responsible AI and privacy considerations
- Improve observability, maintainability, and scalability

## Capstone Learning Objectives

This project is intended to demonstrate practical use of GitHub Copilot across the development lifecycle:

- Using GitHub Copilot Chat for analysis, implementation, debugging, and documentation
- Using inline suggestions to improve productivity
- Working in interactive, Plan, and Autopilot modes
- Creating custom agents and sub-agents
- Designing agent orchestration and handoff workflows
- Applying repository-wide and path-specific instructions
- Building reusable prompt files
- Creating and using agent skills and hooks
- Connecting GitHub, Playwright, and custom MCP servers
- Using Copilot CLI in local workflows
- Exploring GitHub cloud coding agent capabilities
- Applying AI-assisted testing and debugging practices
- Performing code reviews with AI support
- Incorporating responsible AI principles
- Automating validation and delivery with GitHub Actions

## Testing Approach

Planned testing covers multiple levels of quality assurance (unit, API and Playwright E2E tests exist; component tests are in `frontend/`; CI/CD checks are still planned):

- Unit tests for application logic
- API tests for backend behavior
- React component tests
- Playwright browser and end-to-end tests
- CI/CD smoke and regression checks

Detailed test setup and execution instructions will be added as the project develops.

## Responsible AI

TestPilot will document and evaluate AI-assisted outputs rather than treating them as authoritative. Generated tests, diagnoses, and recommendations should be reviewed by human users. The project aims to address accuracy, privacy, traceability, security, bias, and appropriate use of AI-generated code and content.

## Contribution

Development guidelines, setup instructions, issue templates, and contribution standards will be added as the repository evolves.

## Project Status

TestPilot is currently under development. The features and architecture described in this README represent the proposed direction of the project and should not be interpreted as completed functionality.

### Test execution results

Latest recorded verification run (backend pytest, frontend typecheck/tests/build/audit, browser E2E), with exact commands and evidence paths: [docs/test-execution-results.md](docs/test-execution-results.md). Where it differs from the status notes in this section, it reflects the more recent run.

### Backend implementation status

The FastAPI backend (`backend/`) is **implemented and its pytest suite was executed (333 passed on 2026-12-23)**: auth/RBAC, login throttling, users, requirements, test cases, executions, defects, dashboard and CSV export per `docs/api-specification.md`. Browser E2E tests exist (see "Browser E2E tests" below); CI/CD is not implemented. Run the commands below from `backend/` (PowerShell):

```powershell
# 1. Install dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Initialise the database (uses TESTPILOT_DB_PATH, default testpilot.db)
python -m app.cli init-db
$env:TESTPILOT_ADMIN_USERNAME = "<admin username>"
$env:TESTPILOT_ADMIN_PASSWORD = "<password, 12+ chars>"
python -m app.cli create-admin

# 3. Start the API (docs at http://127.0.0.1:8000/docs, health at /health)
uvicorn app.main:app --reload

# 4. Run the tests
python -m pytest
```

Configuration variables are listed in `backend/.env.example`. `TESTPILOT_CORS_ORIGIN` is a comma-separated list of explicit frontend origins (default `http://localhost:5173,http://127.0.0.1:5173`; wildcards are ignored). `localhost` and `127.0.0.1` are different origins, so the browser URL must be in this list.

### Local setup and login (quick path)

There is **no sign-up page by design**: self-registration is disabled (`docs/requirements.md`, assumption 3). The first Admin is created with the `create-admin` command, and Admins then create Tester accounts in the UI. Public registration cannot create Admins because no public registration endpoint exists.

1. **Backend** (terminal 1, from `backend/`): run the install, `init-db`, `create-admin` and `uvicorn` steps above, using your own placeholder-replaced values for `TESTPILOT_ADMIN_USERNAME` / `TESTPILOT_ADMIN_PASSWORD` (set in the shell only; never commit them). Check `http://127.0.0.1:8000/health` returns `{"status":"ok"}`. Use the same `TESTPILOT_DB_PATH` for `create-admin` and `uvicorn`. A relative path (and the default `testpilot.db`) is resolved against `backend/`, not the working directory, so the API and the CLI always use `backend/testpilot.db` even if uvicorn is launched from the repo root (for example with `--app-dir backend`). The backend does **not** read `.env` files itself: set variables in the shell (`$env:NAME = "..."`) before starting it, or your `.env` is ignored.
2. **Frontend** (terminal 2, from `frontend/`): `npm install`, `Copy-Item .env.example .env.local` (`VITE_API_BASE_URL=http://127.0.0.1:8000`), `npm run dev`, then open `http://localhost:5173`.
3. **Log in** with the Admin username and password from step 1.
4. **Create a Tester**: sign in as Admin, open **Users**, choose to create a user, enter a username, email and a password of 12+ characters, keep the role `Tester`, and save. Give the Tester their credentials out of band; they can change the password on the Account page.

Troubleshooting "Unable to reach the server": the message means the browser request failed at network level. Check that the backend is running on port 8000, that `VITE_API_BASE_URL` matches it (restart `npm run dev` after editing `.env.local`), and that the address in the browser bar is listed in `TESTPILOT_CORS_ORIGIN`. A blocked origin shows in the API log as `OPTIONS /api/v1/auth/login 400` (body `Disallowed CORS origin`). The frontend dev server is pinned to port 5173 (`strictPort`): if 5173 is taken, `npm run dev` now exits with an error instead of silently moving to 5174, which the backend would reject. Stop the other dev server, or, to deliberately use another port, start the backend with an explicit list, e.g. `$env:TESTPILOT_CORS_ORIGIN = "http://localhost:5174"` (and run `npm run dev -- --port 5174`). Wildcards are never allowed. A wrong username or password shows a different (401) message. After repeated failures the API answers `429 Too many login attempts` with a `Retry-After` header (default: 5 failures per username or 20 per IP, then a 30 s lockout that doubles up to 15 min; tune with the `TESTPILOT_LOGIN_*` variables in `backend/.env.example`). The lockout is in memory and resets when the backend restarts; restart it to clear a lock during local development. The first Admin may also set an optional `TESTPILOT_ADMIN_EMAIL`; `create-admin` applies the same username (3-50 of letters, digits, `.`, `_`, `-`), email and password (12-128 chars) rules as the API.

Known security limitations (session idle timeout and maximum lifetime, concurrent session cap, token in `sessionStorage`, no CSP or security headers, XSS exposure, dev-dependency audit findings) are listed in `docs/security-review.md`. Known limitations: "open defect" means status other than Resolved/Closed; CSV responses are built from fully fetched rows; inactive users receive 401 (not 403) at login.

### Frontend implementation status

The React + TypeScript frontend (`frontend/`, issue #7) is **implemented and verified by executed runs on 2026-12-23**: `tsc --noEmit` clean, `npm test` 131 passed, `npm run build` succeeded, and `npm audit` reports 0 vulnerabilities (dev dependencies upgraded to vite 8, vitest 5, jsdom 29 and @vitejs/plugin-react 6). It covers login, dashboard, requirements and traceability, test cases, executions, defects, CSV reports, and Admin user management with role-based navigation. CI/CD is not implemented. Details, token-storage decision and limitations: `docs/frontend.md`. The dev server is pinned to port 5173 (`strictPort`). Run from `frontend/` (PowerShell), with the backend running (its default CORS origins already include `http://localhost:5173` and `http://127.0.0.1:5173`):

```powershell
npm install
Copy-Item .env.example .env.local   # sets VITE_API_BASE_URL (default http://127.0.0.1:8000)
npm run dev                         # http://localhost:5173
npm run typecheck
npm test
npm run build
npm audit
```

### Browser E2E tests (Playwright, `automation/e2e/`)

Python Playwright tests (pytest-playwright) cover login, RBAC, login throttling and the requirement to defect workflow. They are maintained by QA; results are recorded in `docs/test-execution-results.md` and artifacts in `evidence/e2e/`. The suite starts its own isolated backend (temporary SQLite database, free port, preferring 8100) and Vite server (preferring 5273), generates synthetic credentials per run, and does not use the servers on 8000/5173. From the repo root (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pip install -r automation\requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium   # one-time browser download
cd automation\e2e
New-Item -ItemType Directory -Force ..\..\evidence\e2e | Out-Null
..\..\.venv\Scripts\python.exe -m pytest --junitxml=..\..\evidence\e2e\junit.xml
```

Optional overrides: `TESTPILOT_E2E_BACKEND_PORT`, `TESTPILOT_E2E_FRONTEND_PORT`, `TESTPILOT_E2E_EXTRA_ENV="NAME=value;NAME2=value"`. These commands were taken from the QA results document; the E2E suite was not run as part of the latest dependency upgrade, so re-run it after upgrading.
