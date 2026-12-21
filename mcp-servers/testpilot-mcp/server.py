import json
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("TestPilot")

DATA_FILE = Path(__file__).parent / "test_data.json"


def load_test_cases() -> list[dict[str, str]]:
    """Load synthetic test cases."""
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


# MCP TOOL 1
@mcp.tool()
def get_test_cases(
    status: Literal["passed", "failed", "pending"] | None = None
) -> list[dict[str, str]]:
    """Retrieve test cases, optionally filtered by status."""
    cases = load_test_cases()

    if status is None:
        return cases

    return [case for case in cases if case["status"] == status]


# MCP TOOL 2
@mcp.tool()
def get_failed_test_cases() -> list[dict[str, str]]:
    """Retrieve all failed test cases."""
    return get_test_cases("failed")


# MCP TOOL 3
@mcp.tool()
def get_execution_summary() -> dict[str, int | float]:
    """Calculate execution statistics from the test dataset."""
    cases = load_test_cases()

    passed = sum(c["status"] == "passed" for c in cases)
    failed = sum(c["status"] == "failed" for c in cases)
    pending = sum(c["status"] == "pending" for c in cases)

    executed = passed + failed

    pass_rate = (
        round(passed / executed * 100, 2)
        if executed else 0.0
    )

    return {
        "total": len(cases),
        "passed": passed,
        "failed": failed,
        "pending": pending,
        "executed": executed,
        "pass_rate": pass_rate
    }


# MCP RESOURCE
@mcp.resource("testpilot://test-cases")
def test_case_resource() -> str:
    """Expose the synthetic test dataset as a resource."""
    return json.dumps(load_test_cases(), indent=2)


# MCP PROMPT
@mcp.prompt()
def quality_review() -> str:
    """Provide a reusable quality review request."""
    return (
        "Review the TestPilot synthetic test execution data. "
        "Identify failed test cases, pending tests, "
        "coverage gaps and recommended next actions. "
        "Clearly distinguish sample data from actual test evidence."
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")