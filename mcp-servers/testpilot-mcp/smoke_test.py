import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import AnyUrl


async def main():
    server = Path(__file__).parent / "server.py"

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(server)]
    )

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}

            assert {
                "get_test_cases",
                "get_failed_test_cases",
                "get_execution_summary"
            }.issubset(names)

            print("PASS: Tool discovery")

            result = await session.call_tool(
                "get_execution_summary",
                arguments={}
            )

            assert not result.isError
            print("PASS: Tool execution")
            print(result.content)

            resource = await session.read_resource(
                AnyUrl("testpilot://test-cases")
            )

            assert resource.contents
            print("PASS: Resource retrieval")

            prompt = await session.get_prompt(
                "quality_review"
            )

            assert prompt.messages
            print("PASS: Prompt retrieval")


if __name__ == "__main__":
    asyncio.run(main())