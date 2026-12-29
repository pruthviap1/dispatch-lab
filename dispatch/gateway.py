"""MCP over a real stdio subprocess. Only static fixture data crosses this boundary."""

import asyncio
import sys
from contextlib import asynccontextmanager

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from .market import VISITS, board, offers


class ToolFailure(Exception):
    """No plan can be trusted without consistent quotes."""


class Gateway:
    def __init__(self, session):
        self.session = session

    async def call(self, name, **args):
        try:
            async with asyncio.timeout(8):
                result = await self.session.call_tool(name, args)
        except Exception as exc:
            raise ToolFailure("Dispatch tool unavailable") from exc
        data = result.structuredContent
        if result.isError or not isinstance(data, dict):
            raise ToolFailure("Invalid dispatch response")
        # The local fixture acts as an independent contract for this sandbox.
        # An external service would require a different validation boundary.
        if name == "read_shift":
            expected = board()
        elif name == "inspect_routes" and args.get("skill") in {j["skill"] for j in VISITS}:
            expected = {"routes": offers(args["skill"])}
        elif name == "reserve_routes":
            expected = {"routes": offers(reserve=True)}
        else:
            raise ToolFailure("Unknown tool")
        if data != expected:
            raise ToolFailure("Inconsistent quote data")
        return data


@asynccontextmanager
async def connected():
    params = StdioServerParameters(command=sys.executable, args=["-m", "dispatch.tools"])
    async with stdio_client(params) as channels:
        async with ClientSession(*channels) as session:
            await session.initialize()
            yield Gateway(session)
