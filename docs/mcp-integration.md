# MCP Integration

This document describes the Model Context Protocol (MCP) integrations used by TestPilot: GitHub, Playwright and the custom TestPilot MCP server. It was written from the files in this repository and from verification results reported by the project owner.

## Status summary

| Integration | Transport | Status | Source of truth |
|---|---|---|---|
| GitHub (read-only issues) | HTTP (remote) | Implemented; issue retrieval verified | `.github/mcp.json` |
| Playwright | stdio (local process) | Implemented; seven functional checks completed | `.github/mcp.json` |
| TestPilot (custom) | stdio (local process) | Implemented; smoke test and agent invocation verified | `mcp-servers/testpilot-mcp/` |

Only the three TestPilot tools, one resource and one prompt below exist. Nothing else is implemented. Any additional MCP tooling is planned only.

## 1. Architecture and transports

```text
Copilot agent (custom agent / subagent)
        |
        |  MCP client
        +--------------------+---------------------------+
        |                    |                           |
  HTTP (remote)         stdio (local)               stdio (local)
        |                    |                           |
GitHub MCP endpoint   @playwright/mcp (npx)     mcp-servers/testpilot-mcp/server.py
(issues, read-only)   Microsoft Edge, isolated  (FastMCP, synthetic data)
```

| Transport | Used by | How it works |
|---|---|---|
| `http` | `github-personal` | The client calls a remote MCP endpoint and authenticates with a bearer token from an environment variable. |
| `stdio` / local | `playwright`, TestPilot | The client launches the server as a child process and exchanges MCP messages over stdin/stdout. |

The TestPilot server calls `mcp.run(transport="stdio")` in `server.py`.

## 2. Prerequisites

- Python 3 with `pip` (the server depends on `mcp==1.30.0`, pinned in `mcp-servers/testpilot-mcp/requirements.txt`).
- Node.js with `npx` (for Playwright MCP).
- Microsoft Edge (the Playwright configuration uses `--browser msedge`).
- A GitHub personal access token (PAT) in the `TESTPILOT_GITHUB_PAT` environment variable. See [Authentication](#7-authentication).

## 3. Installation and configuration

### 3.1 GitHub and Playwright (`.github/mcp.json`)

Both servers are declared in `.github/mcp.json`:

| Server | Setting | Value |
|---|---|---|
| `github-personal` | `type` | `http` |
| | `url` | `https://api.githubcopilot.com/mcp/x/issues/readonly` |
| | `Authorization` header | `Bearer ${TESTPILOT_GITHUB_PAT}` (read from the environment) |
| | allowed `tools` | `issue_read`, `list_issues`, `search_issues` |
| `playwright` | `type` | `local` |
| | command | `cmd.exe /d /c npx -y @playwright/mcp@latest --isolated --browser msedge` |
| | allowed `tools` | `*` |

The Playwright command is Windows-specific because it launches through `cmd.exe`. The `--isolated` flag keeps each browser session in a temporary profile.

Set the token for the current PowerShell session (never write the value into a file in the repository):

```powershell
$env:TESTPILOT_GITHUB_PAT = "<your-token>"
```

### 3.2 Custom TestPilot MCP server

```powershell
cd mcp-servers\testpilot-mcp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Run the server manually (it waits for MCP messages on stdin; stop it with Ctrl+C):

```powershell
python server.py
```

> **Registration gap:** `.github/mcp.json` does not currently contain a `testpilot` entry. The QA agent references tools named `testpilot/...`, so the server must be registered under the name `testpilot` in the MCP configuration of the client that runs the agent. The registration used during verification was not found in this repository. See [Known limitations](#10-known-limitations-and-risks).

A registration for a stdio server would take this general shape. This is an illustration only and is not present in the repository:

```json
"testpilot": {
  "type": "local",
  "command": "python",
  "args": ["mcp-servers/testpilot-mcp/server.py"],
  "tools": ["*"]
}
```

## 4. Custom TestPilot MCP server

Implemented in `mcp-servers/testpilot-mcp/server.py` using `FastMCP("TestPilot")`. All data comes from `test_data.json`, which holds **five synthetic test cases** (`TC-001` to `TC-005`) mapped to `REQ-001` to `REQ-003`. The data is sample data and not real test evidence.

### Tools

| Tool | Arguments | Returns |
|---|---|---|
| `get_test_cases` | optional `status`: `passed`, `failed` or `pending` | List of test cases, filtered by status when given |
| `get_failed_test_cases` | none | Test cases with status `failed` |
| `get_execution_summary` | none | `total`, `passed`, `failed`, `pending`, `executed`, `pass_rate` |

`pass_rate` is `passed / (passed + failed) * 100`, rounded to two decimals. Pending cases are excluded from the rate. It is `0.0` when nothing has been executed.

For the bundled dataset (3 passed, 1 failed, 1 pending) the expected summary is `total: 5`, `executed: 4`, `pass_rate: 75.0`.

### Resource

| URI | Content |
|---|---|
| `testpilot://test-cases` | The full synthetic dataset as JSON text |

### Prompt

| Name | Purpose |
|---|---|
| `quality_review` | Asks the model to review the synthetic execution data, identify failed and pending tests, coverage gaps and next actions, and to separate sample data from real test evidence |

## 5. Python smoke test

`mcp-servers/testpilot-mcp/smoke_test.py` starts `server.py` over stdio with the current Python interpreter and checks tool discovery, tool execution, resource retrieval and prompt retrieval.

```powershell
cd mcp-servers\testpilot-mcp
python smoke_test.py
```

Expected output on success includes these lines, with the summary content printed after the second:

```text
PASS: Tool discovery
PASS: Tool execution
PASS: Resource retrieval
PASS: Prompt retrieval
```

Verification: the process exits with code 0 and all four `PASS` lines appear. An `AssertionError` or a missing line means a failure.

The smoke test asserts only that the three tools exist, that the summary call does not return an error, and that the resource and prompt return content. It does not assert the 75% value.

## 6. Agent-specific tool permissions

Agents in `.github/agents/` use `strict-tools-list: true` where noted, which limits each agent to the tools listed in its front matter.

| Agent | Tools |
|---|---|
| Architect | `read`, `search`, `github-mcp-server/issue_read`, `github-mcp-server-issue_read` |
| QA | `read`, `search`, `edit`, `execute`, `testpilot/get_test_cases`, `testpilot/get_failed_test_cases`, `testpilot/get_execution_summary` |
| Developer | `read`, `search`, `edit`, `execute` |
| DevOps | `read`, `search`, `edit`, `execute` |
| Documentation | `read`, `search`, `edit` |
| Security | `read`, `search` |
| Orchestrator | `read`, `search`, `task` |

Notes:

- Architect and QA are the only agents with MCP tools. Architect is limited to reading issues. QA is limited to the three read-only TestPilot tools.
- The Architect lists the tool in two name forms (`github-mcp-server/issue_read` and `github-mcp-server-issue_read`). Tool access had to be corrected before the Architect could call GitHub MCP, as described in [Verification results](#9-verification-results).
- At the server level, `github-personal` exposes only `issue_read`, `list_issues` and `search_issues`. No write operations are exposed.

## 7. Authentication

| Server | Authentication |
|---|---|
| GitHub | Bearer token from the `TESTPILOT_GITHUB_PAT` environment variable, referenced as `${TESTPILOT_GITHUB_PAT}` in `.github/mcp.json` |
| Playwright | None. It runs a local, isolated Edge session |
| TestPilot | None. It is a local stdio process that reads a local JSON file |

Rules:

- Never commit a token. `.env` and `.env.*` files (except `.env.example`) are gitignored.
- Use a PAT with the minimum scope required for read-only issue access.
- Do not paste tokens into prompts, logs or documentation.

## 8. Manual approvals

- Tool calls to MCP servers may prompt for approval in the Copilot client. Review each prompt before approving it.
- Repository policy (`AGENTS.md`) requires approval before destructive commands, external write operations, and any push, merge or deploy.
- The Playwright server is configured with `tools: ["*"]`, so every browser action it offers is available. Approve browser actions deliberately and use only synthetic data.
- The exact approval prompts shown by the client are not configured in this repository, and none are documented here.

## 9. Verification results

These results were reported by the project owner. No screenshots or logs are stored in this repository.

| # | Result | Notes |
|---|---|---|
| 1 | GitHub issue retrieval succeeded | Retrieved through `issue_read` |
| 2 | Playwright completed seven functional checks | The check list is not recorded in this repository. The local demo page is `automation/mcp-demo/index.html`. |
| 3 | Custom TestPilot MCP returned a 75% synthetic pass rate | Matches the bundled data: 3 passed out of 4 executed. This is not real test evidence. |
| 4 | QA subagent invoked the TestPilot MCP | |
| 5 | Architect subagent invoked GitHub MCP after tool access was corrected | Retrieved GitHub issue #5, "Design application architecture". Acceptance criteria were found to be missing. |

## 10. Known limitations and risks

- **Unresolved private repository PAT access.** The PAT-based GitHub MCP connection (`github-personal`) has not been confirmed to work against private repositories. The cause is unresolved. Until it is fixed, do not rely on this server for private repository data. The successful issue retrieval above does not prove private access.
- **The TestPilot server is not registered in `.github/mcp.json`.** The registration that was used is undocumented.
- **Playwright pins no version.** `@playwright/mcp@latest` can change behaviour between runs.
- **Playwright is Windows-specific** (`cmd.exe`) and depends on Edge. Other platforms need a different command.
- **Playwright allows all tools** (`"*"`).
- **TestPilot data is static and synthetic.** The server does not connect to the planned backend, SQLite database or real execution results.
- **The smoke test is shallow.** It does not verify data values, filtering or error handling. There are no Pytest tests for the MCP server.
- **Subagent tool names are fragile.** The Architect needs tool names that match how the client exposes the GitHub MCP tool, which is why two forms are listed.

## 11. Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| GitHub MCP returns 401 or 403 | `TESTPILOT_GITHUB_PAT` is unset, expired or lacks scope | Set the variable in the same shell that launches the client, then check the token scope. Private repositories remain an unresolved limitation. |
| GitHub tool is missing for the Architect | Tool name in the agent front matter does not match the exposed name | Check both name forms in `architect.agent.md` and restart the session after editing |
| Playwright server does not start | Node.js or `npx` is missing, or Edge is not installed | Run `npx -y @playwright/mcp@latest --help` and confirm Edge is installed |
| `ModuleNotFoundError: mcp` | Dependencies are not installed in the active environment | Activate the virtual environment and run `pip install -r requirements.txt` |
| Smoke test hangs | Another process is using the interpreter, or the server crashed on start | Run `python server.py` directly and read the error output |
| QA agent cannot find `testpilot/...` tools | The server is not registered under the name `testpilot` | Register it in the client's MCP configuration |

## 12. Subagent orchestration

The Orchestrator agent has the `task` tool and delegates work to specialised agents. MCP access is not inherited, because each agent is limited to its own tool list.

| Delegated agent | MCP tools it can use | Verified use |
|---|---|---|
| Architect | GitHub `issue_read` | Retrieved issue #5 and identified missing acceptance criteria |
| QA | TestPilot `get_test_cases`, `get_failed_test_cases`, `get_execution_summary` | Invoked the TestPilot MCP successfully |

Guidance:

1. Delegate MCP-dependent work only to an agent that lists the tool.
2. Give subagents a short goal and constraints. Tell them not to fall back to other tools if an MCP call fails, and to report the actual error.
3. Report which MCP tool was called and what it returned. Do not infer results.

## 13. Missing information requiring verification

- The exact client configuration used to register the TestPilot MCP server.
- The list of the seven Playwright checks and where their results are stored.
- The cause of the private repository PAT access failure and the PAT scope in use.
- The GitHub issue that tracks the MCP work, if one exists. It is not referenced here. Issue #5 is cited only as the item retrieved during verification.
