"""Keep the plugin manifest and skills in step with the server."""
import json
import re
import tomllib
from pathlib import Path

import pytest
from mcp.server.fastmcp import FastMCP

import nseindia_mcp
from nseindia_mcp.tools import register_tools

ROOT = Path(__file__).parent.parent
SKILLS = sorted((ROOT / "skills").glob("*/SKILL.md"))


def test_versions_match():
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert plugin["version"] == project["version"] == nseindia_mcp.__version__
    assert plugin["mcpServers"]["nse"]["args"][-1] in project["scripts"]


@pytest.mark.parametrize("path", SKILLS, ids=lambda p: p.parent.name)
async def test_skills_only_name_real_tools(path, client):
    server = FastMCP("test")
    register_tools(server, client)
    tools = {t.name for t in await server.list_tools()}
    named = set(re.findall(r"`((?:get|search)_\w+)`", path.read_text(encoding="utf-8")))
    assert named and named <= tools


async def test_website_lists_every_tool(client):
    server = FastMCP("test")
    register_tools(server, client)
    page = (ROOT / "docs/index.html").read_text(encoding="utf-8")
    assert set(re.findall(r'<tr id="(\w+)"', page)) == {t.name for t in await server.list_tools()}
