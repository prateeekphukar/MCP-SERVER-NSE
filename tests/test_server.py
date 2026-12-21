"""Drive the server through a real MCP client session."""
import json

import pytest
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session as connect

from nseindia_mcp.tools import register_tools


@pytest.fixture
def server(client):
    server = FastMCP("test")
    register_tools(server, client)
    return server


async def test_every_tool_is_registered_and_described(server):
    async with connect(server) as session:
        tools = (await session.list_tools()).tools
        resources = (await session.list_resources()).resources
    assert len(tools) == 33 and len(resources) == 4
    assert all(t.description and t.annotations.readOnlyHint for t in tools)


async def test_tool_result(server):
    async with connect(server) as session:
        result = await session.call_tool("get_index_data", {"index_name": "NIFTY 50"})
    assert not result.isError
    assert result.structuredContent["result"]["value"] == 25562.55
    assert None not in result.structuredContent["result"].values()


async def test_nse_failures_reach_the_client_as_errors(server, nse):
    nse.override["/api/allIndices"] = {}
    async with connect(server) as session:
        result = await session.call_tool("get_india_vix", {})
    assert result.isError and "NSE returned an empty response" in result.content[0].text


async def test_a_changed_nse_format_is_explained(server, nse):
    nse.override["/api/allIndices"] = {"renamed": []}
    async with connect(server) as session:
        result = await session.call_tool("get_india_vix", {})
    assert result.isError and "format NSE sends has changed" in result.content[0].text


async def test_too_many_quotes_are_refused_up_front(server, nse):
    async with connect(server) as session:
        result = await session.call_tool("get_multiple_quotes", {"symbols": ["TCS"] * 21})
    assert result.isError and "20" in result.content[0].text and not nse.requests


async def test_option_chain_is_trimmed_around_the_spot_price(server):
    async with connect(server) as session:
        near = await session.call_tool("get_option_chain", {"symbol": "NIFTY", "strikes_around_atm": 1})
        full = await session.call_tool("get_option_chain", {"symbol": "NIFTY", "strikes_around_atm": 0})
        one = await session.call_tool("get_options_for_strike", {"symbol": "NIFTY", "strike_price": 25550})
    strikes = [s["strike_price"] for s in near.structuredContent["result"]["strikes"]]
    assert strikes == [25500, 25550, 25600]
    assert len(full.structuredContent["result"]["strikes"]) == 5
    assert one.structuredContent["result"]["ce"]["ltp"] == 85.45


async def test_resource(server):
    async with connect(server) as session:
        contents = (await session.read_resource("market://status")).contents
    assert json.loads(contents[0].text)["status"] == "closed"
