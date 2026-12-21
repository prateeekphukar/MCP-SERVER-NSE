"""Start the server the way an MCP client does."""
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def test_server_starts_over_stdio():
    command = StdioServerParameters(command=sys.executable, args=["-m", "nseindia_mcp.server"])
    async with stdio_client(command) as streams, ClientSession(*streams) as session:
        info = await session.initialize()
        assert info.serverInfo.name == "nse-india"
        assert len((await session.list_tools()).tools) == 33
