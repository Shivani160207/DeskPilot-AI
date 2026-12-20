"""The agent uses MCP initialize/list_tools/call_tool over JSON-RPC stdio."""
import json
import sys
from datetime import timedelta
from anyio import fail_after
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def lookup_leave(database_url: str, principal: str, employee_id: str) -> dict:
    # The principal is supplied by the trusted API session, not by model output or user text.
    server = StdioServerParameters(
        command=sys.executable, args=["-m", "deskpilot.mcp_server"],
        env={"MCP_DATABASE_URL": database_url, "DESKPILOT_AUTH_EMPLOYEE": principal},
    )
    with fail_after(15):
        async with stdio_client(server) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                available = await session.list_tools()
                if "get_leave_balance" not in {tool.name for tool in available.tools}:
                    raise RuntimeError("Required MCP tool is missing")
                result = await session.call_tool("get_leave_balance", {"employee_id": employee_id},
                                                 read_timeout_seconds=timedelta(seconds=10))
                if result.isError:
                    raise RuntimeError("MCP tool failed")
                data = result.structuredContent
                if data is None:
                    data = json.loads(result.content[0].text)
                if "result" in data and isinstance(data["result"], dict):
                    data = data["result"]
                return data
