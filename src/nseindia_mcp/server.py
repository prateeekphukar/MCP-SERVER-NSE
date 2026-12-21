"""MCP server entry point. Runs over stdio."""

from mcp.server.fastmcp import FastMCP

from .client import NSEClient
from .config import ServerConfig
from .tools import register_tools

mcp = FastMCP(
    "nse-india",
    instructions=(
        "Market data from the National Stock Exchange of India (NSE): quotes, history, "
        "indices, option chains and analytics, futures, movers, deals and corporate actions. "
        "Symbols are NSE symbols such as RELIANCE or M&M; index options use NIFTY or BANKNIFTY. "
        "Prices are in INR. Data comes from NSE's public website and can be delayed. "
        "It is for research and education and is not investment advice."
    ),
)
register_tools(mcp, NSEClient(ServerConfig.from_env()))


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
