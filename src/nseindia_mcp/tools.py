"""MCP Tools for NSE India Server"""

from typing import Optional, List, Dict, Any, Union
from datetime import date, datetime
from mcp.server.fastmcp import FastMCP

from .client import NSEClient
from .models import (
    StockQuote, IndexData, FuturesData, OptionsData,
    HistoricalData, CompanyInfo, CorporateAction,
    MutualFundData, CurrencyData, MarketStatusInfo
)
from .config import IndexConfig


def create_tools(client: NSEClient) -> Dict[str, Any]:
    """Create MCP tools for the server"""
    
    # Get index configuration
    index_config = IndexConfig()
    all_indices = index_config.get_all_indices()
    
    def register_market_status_tools(mcp: FastMCP):
        """Register market status tools"""
        
        @mcp.tool()
        async def get_market_status() -> Dict[str, Any]:
            """Get current NSE market status (open/closed/pre-open)"""
            status = await client.get_market_status()
            return status.to_dict()
        
        @mcp.tool()
        async def is_market_open() -> Dict[str, Any]:
            """Check if NSE market is currently open for trading"""
            from .utils import is_market_open
            return {
                "is_open": is_market_open(),
                "timestamp": datetime.now().isoformat()
            }
        
        @mcp.tool()
        async def get_market_session() -> Dict[str, Any]:
            """Get current market session (pre_open, open, post_close, closed)"""
            from .utils import get_market_session
            return {
                "session": get_market_session(),
                "timestamp": datetime.now().isoformat()
            }
    
    def register_equity_tools(mcp: FastMCP):
        """Register equity data tools"""
        
        @mcp.tool()
        async def get_quote(symbol: str) -> Dict[str, Any]:
            """Get real-time quote for a stock symbol"""
            quote = await client.get_quote(symbol)
            if quote:
                return quote.to_dict()
            return {"error": f"Could not fetch quote for {symbol}"}
        
        @mcp.tool()
        async def get_multiple_quotes(symbols: List[str]) -> List[Dict[str, Any]]:
            """Get real-time quotes for multiple stock symbols"""
            quotes = await client.get_multiple_quotes(symbols)
            return [q.to_dict() for q in quotes]
        
        @mcp.tool()
        async def get_top_gainers(limit: int = 10) -> List[Dict[str, Any]]:
            """Get top gaining stocks"""
            return await client.get_top_gainers(limit)
        
        @mcp.tool()
        async def get_top_losers(limit: int = 10) -> List[Dict[str, Any]]:
            """Get top losing stocks"""
            return await client.get_top_losers(limit)
        
        @mcp.tool()
        async def get_most_active(limit: int = 10) -> List[Dict[str, Any]]:
            """Get most active stocks by volume"""
            return await client.get_most_active(limit)
        
        @mcp.tool()
        async def get_advances_declines() -> Dict[str, Any]:
            """Get market advances and declines"""
            return await client.get_advances_declines()
        
        @mcp.tool()
        async def search_symbols(query: str) -> List[Dict[str, Any]]:
            """Search for stocks by name or symbol"""
            return await client.search_symbols(query)
        
        @mcp.tool()
        async def get_symbol_info(symbol: str) -> Dict[str, Any]:
            """Get comprehensive information for a symbol"""
            return await client.get_symbol_info(symbol)
    
    def register_index_tools(mcp: FastMCP):
        """Register index data tools"""
        
        @mcp.tool()
        async def get_all_indices() -> List[Dict[str, Any]]:
            """Get real-time data for all major indices"""
            indices = await client.get_all_indices()
            return [idx.to_dict() for idx in indices]
        
        @mcp.tool()
        async def get_index_data(index_name: str) -> Dict[str, Any]:
            """Get real-time data for a specific index"""
            index = await client.get_index_data(index_name)
            if index:
                return index.to_dict()
            return {"error": f"Could not fetch data for index: {index_name}"}
        
        @mcp.tool()
        async def get_nifty_50() -> Dict[str, Any]:
            """Get real-time NIFTY 50 index data"""
            return await client.get_index_data("NIFTY 50")
        
        @mcp.tool()
        async def get_nifty_bank() -> Dict[str, Any]:
            """Get real-time NIFTY BANK index data"""
            return await client.get_index_data("NIFTY BANK")
        
        @mcp.tool()
        async def get_nifty_it() -> Dict[str, Any]:
            """Get real-time NIFTY IT index data"""
            return await client.get_index_data("NIFTY IT")
        
        @mcp.tool()
        async def get_nifty_auto() -> Dict[str, Any]:
            """Get real-time NIFTY AUTO index data"""
            return await client.get_index_data("NIFTY AUTO")
        
        @mcp.tool()
        async def get_nifty_fmcg() -> Dict[str, Any]:
            """Get real-time NIFTY FMCG index data"""
            return await client.get_index_data("NIFTY FMCG")
