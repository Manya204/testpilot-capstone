# Copilot Instructions — TestPilot

TestPilot is an AI-assisted QE / test management platform (GitHub Copilot GH-300 capstone). The repo is currently **scaffolding only**: top-level folders exist but contain no code yet, and the README lists features as "planned". No build, test, or lint commands exist yet — don't invent them; add them here once real tooling is introduced.

## Planned architecture

- `frontend/` — React test dashboard.
- `backend/` — Python FastAPI REST API with SQLite persistence (test plans, suites, cases, execution records/results, requirement traceability).
- `automation/` — Pytest (API/unit) and Playwright (browser/E2E) tests.
- `mcp-servers/` — custom MCP server integrations (alongside GitHub and Playwright MCP).
- `docs/`, `evidence/` — documentation and capstone evidence artifacts.
- `.github/` — has empty `agents/`, `hooks/`, `instructions/`, `prompts/`, `skills/`, `workflows/` dirs reserved for Copilot customizations and GitHub Actions CI/CD.

## Conventions

- Secrets: `.env` / `.env.*` (except `.env.example`), `*.pem`, `*.key` are gitignored — never commit credentials; provide `.env.example` for config.
- Python artifacts (`.venv/`, `__pycache__/`, `.pytest_cache/`, `.coverage`) and Node artifacts (`node_modules/`, `dist/`, `build/`) are gitignored.
- The project emphasizes traceable, reproducible, responsible-AI workflows; keep AI-generated tests/artifacts reviewable and traceable to requirements.

## Development conventions

- Use React for frontend development.
- Use Python FastAPI for REST API development.
- Use SQLite for local database persistence.
- Use Pytest for unit and API testing.
- Use Playwright for browser automation.
- Keep frontend, backend and automation code separated.
- Maintain requirement-to-test-case traceability.
- Update documentation when architecture or functionality changes.
- Use GitHub issues as the source of task requirements.
- Follow applicable path-specific instructions.
- Keep the README and implementation status accurate.
- Do not introduce additional frameworks without approval.
- Docker integration is deferred until the CI/CD phase.