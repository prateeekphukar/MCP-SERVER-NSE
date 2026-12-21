"""NSE India MCP Server

A comprehensive Model Context Protocol server for accessing
real-time and historical data from the National Stock Exchange of India.

This server provides high-frequency access to:
- Equity market data (prices, volumes, depth)
- Index data (NIFTY, Bank, Auto, IT, etc.)
- Derivatives (F&O) data
- Historical data
- Market status and trading sessions
- Company fundamentals and corporate actions
- ETF data
- USDINR futures price
"""

__version__ = "0.3.0"
__author__ = "NSE India MCP Team"

from .client import NSEClient, NSEError
from .models import *  # noqa: F403

__all__ = [
    "NSEClient",
    "NSEError",
    "__version__",
]
