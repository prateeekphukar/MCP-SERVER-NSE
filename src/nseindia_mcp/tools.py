"""MCP tools and resources for the NSE India server."""

import functools
import logging
from typing import Any, Callable, Dict, List

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .analysis import analyze_option_chain
from .client import NSEClient, NSEError

logger = logging.getLogger(__name__)

# Each quote takes two requests, and NSE_RATE_LIMIT allows 50 a minute
MAX_QUOTES = 20


def _compact(model: Any) -> Dict[str, Any]:
    """A model as a dict, without the fields NSE gave no value for."""
    return {k: v for k, v in model.to_dict().items() if v is not None}


def _explain_format_changes(fn: Callable) -> Callable:
    """Turn the errors caused by a missing or renamed NSE field into a clear one."""

    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return await fn(*args, **kwargs)
        except (KeyError, IndexError, TypeError, AttributeError, ValueError) as exc:
            logger.exception("%s could not read NSE's response", fn.__name__)
            raise NSEError(
                f"Could not read NSE's response. The format NSE sends has changed ({exc!r})"
            ) from exc

    return wrapper


def register_tools(mcp: FastMCP, client: NSEClient) -> None:
    """Register every tool and resource on the server."""

    def tool(fn: Callable) -> Callable:
        annotations = ToolAnnotations(readOnlyHint=True, openWorldHint=True)
        return mcp.tool(annotations=annotations)(_explain_format_changes(fn))

    def resource(uri: str) -> Callable:
        register = mcp.resource(uri, mime_type="application/json")
        return lambda fn: register(_explain_format_changes(fn))

    # ---------------------------------------------------------------- stocks

    @tool
    async def get_stock_quote(symbol: str) -> Dict[str, Any]:
        """Quote for an NSE stock: price, OHLC, volume, VWAP, delivery %, 52-week range,
        price band and the top 5 bids and asks (empty outside market hours)."""
        return _compact(await client.get_quote(symbol))

    @tool
    async def get_multiple_quotes(symbols: List[str]) -> List[Dict[str, Any]]:
        """Quotes for up to 20 NSE stocks at once. Fails if any symbol is unknown."""
        if len(symbols) > MAX_QUOTES:
            raise NSEError(f"At most {MAX_QUOTES} symbols per call, got {len(symbols)}")
        return [_compact(q) for q in await client.get_multiple_quotes(symbols)]

    @tool
    async def search_stock(query: str) -> List[Dict[str, Any]]:
        """Find NSE stocks by company name or partial symbol."""
        return await client.search_symbols(query)

    @tool
    async def get_company_info(symbol: str) -> Dict[str, Any]:
        """Company name, sector, industry, ISIN, listing date and face value."""
        return _compact(await client.get_company_info(symbol))

    @tool
    async def get_corporate_actions(symbol: str) -> List[Dict[str, Any]]:
        """Dividends, bonuses, splits and rights for a stock, with ex and record dates."""
        return [_compact(a) for a in await client.get_corporate_actions(symbol)]

    @tool
    async def get_historical_data(
        symbol: str, days: int = 30, start_date: str = "", end_date: str = ""
    ) -> List[Dict[str, Any]]:
        """Daily OHLCV for a stock, oldest first, up to 365 days per call.

        Covers the last `days` calendar days, or start_date to end_date (YYYY-MM-DD).
        Prices are not adjusted for splits or bonuses, so a 1:1 bonus looks like a 50%
        fall. Check get_corporate_actions before calculating returns.
        """
        rows = await client.get_historical_data(symbol, start_date, end_date, days)
        return [_compact(r) for r in rows]

    # --------------------------------------------------------------- options

    @tool
    async def get_expiry_dates(symbol: str) -> List[str]:
        """Option expiry dates for a stock or index, nearest first."""
        return await client.get_expiry_dates(symbol)

    @tool
    async def get_option_chain(
        symbol: str, expiry: str = "", strikes_around_atm: int = 10
    ) -> Dict[str, Any]:
        """Option chain for one expiry: LTP, OI, change in OI, volume, IV, best bid and ask.

        symbol: NIFTY, BANKNIFTY, FINNIFTY, MIDCPNIFTY, NIFTYNXT50 or an F&O stock.
        expiry: e.g. '29-Dec-2026'. Defaults to the nearest.
        strikes_around_atm: strikes to return on each side of the spot price; 0 for all.
        """
        chain = await client.get_option_chain(symbol, expiry)
        if strikes_around_atm > 0:
            spot, strikes = chain["underlying_value"], chain["strikes"]
            atm = min(range(len(strikes)), key=lambda i: abs(strikes[i]["strike_price"] - spot))
            low = max(0, atm - strikes_around_atm)
            chain = {**chain, "strikes": strikes[low:atm + strikes_around_atm + 1]}
        return chain

    @tool
    async def get_options_for_strike(
        symbol: str, strike_price: float, expiry: str = ""
    ) -> Dict[str, Any]:
        """Call and put data for one strike. Defaults to the nearest expiry."""
        chain = await client.get_option_chain(symbol, expiry)
        match = [s for s in chain["strikes"] if s["strike_price"] == strike_price]
        if not match:
            raise ValueError(f"No {strike_price:g} strike for {chain['symbol']} {chain['expiry']}")
        return {
            "symbol": chain["symbol"],
            "expiry": chain["expiry"],
            "underlying_value": chain["underlying_value"],
            "timestamp": chain["timestamp"],
            **match[0],
        }

    async def analysis(symbol: str, expiry: str, *fields: str) -> Dict[str, Any]:
        result = analyze_option_chain(await client.get_option_chain(symbol, expiry))
        if not fields:
            return result
        common = ("symbol", "underlying_value", "expiry", "timestamp")
        return {k: result[k] for k in common + fields}

    @tool
    async def get_option_chain_analysis(symbol: str, expiry: str = "") -> Dict[str, Any]:
        """Everything derived from an option chain: PCR, max pain, OI support and
        resistance, OI buildup and ATM IV. Defaults to the nearest expiry.

        Prefer this over calling get_pcr, get_max_pain, get_oi_analysis and get_iv_data.
        The sentiment label is a rule of thumb based only on PCR by OI:
        above 1.3 bullish, 0.9-1.3 neutral, 0.5-0.9 bearish, up to 0.5 strongly bearish.
        """
        return await analysis(symbol, expiry)

    @tool
    async def get_pcr(symbol: str, expiry: str = "") -> Dict[str, Any]:
        """Put-call ratio by OI and by volume."""
        return await analysis(
            symbol, expiry, "pcr_oi", "pcr_volume", "total_ce_oi", "total_pe_oi", "sentiment"
        )

    @tool
    async def get_max_pain(symbol: str, expiry: str = "") -> Dict[str, Any]:
        """Max pain strike and its distance from the spot price."""
        return await analysis(symbol, expiry, "max_pain", "max_pain_distance_pct")

    @tool
    async def get_oi_analysis(symbol: str, expiry: str = "") -> Dict[str, Any]:
        """Strikes with the most open interest and the largest increases in it."""
        return await analysis(
            symbol, expiry, "total_ce_oi", "total_pe_oi",
            "support_levels_by_pe_oi", "resistance_levels_by_ce_oi",
            "top_ce_oi_buildup", "top_pe_oi_buildup",
        )

    @tool
    async def get_iv_data(symbol: str, expiry: str = "") -> Dict[str, Any]:
        """Implied volatility for the three strikes nearest the spot price."""
        return await analysis(symbol, expiry, "atm_implied_volatility")

    @tool
    async def get_futures(symbol: str) -> List[Dict[str, Any]]:
        """Futures contracts for an index or F&O stock: price, OHLC, volume and OI."""
        return [_compact(f) for f in await client.get_futures_data(symbol)]

    # --------------------------------------------------- market and indices

    @tool
    async def get_market_status() -> Dict[str, Any]:
        """Whether NSE is open, closed or in pre-open, as reported by NSE, per segment."""
        return _compact(await client.get_market_status())

    @tool
    async def get_market_overview() -> List[Dict[str, Any]]:
        """Every NSE index with its price, change, breadth and valuation (135+ rows).

        For one index use get_index_data; for sectors use get_sector_performance.
        """
        return [_compact(i) for i in await client.get_all_indices()]

    @tool
    async def get_index_data(index_name: str) -> Dict[str, Any]:
        """One index by its full name, e.g. NIFTY 50, NIFTY BANK, NIFTY IT."""
        return _compact(await client.get_index_data(index_name))

    @tool
    async def get_index_constituents(index_name: str) -> List[Dict[str, Any]]:
        """The stocks in an index with their current prices."""
        return await client.get_index_constituents(index_name)

    @tool
    async def get_index_history(
        index_name: str, days: int = 30, start_date: str = "", end_date: str = ""
    ) -> List[Dict[str, Any]]:
        """Daily OHLC for an index, oldest first, up to 365 days per call.

        Covers the last `days` calendar days, or start_date to end_date (YYYY-MM-DD).
        """
        rows = await client.get_historical_index_data(index_name, days, start_date, end_date)
        return [_compact(r) for r in rows]

    @tool
    async def get_sector_performance() -> List[Dict[str, Any]]:
        """NSE's sectoral indices plus NIFTY BANK, best performer first."""
        sectors = [
            i for i in await client.get_all_indices()
            if i.category == "SECTORAL INDICES" or i.name == "NIFTY BANK"
        ]
        sectors.sort(key=lambda i: i.percent_change or 0, reverse=True)
        return [_compact(i) for i in sectors]

    @tool
    async def get_india_vix() -> Dict[str, Any]:
        """India VIX, the expected volatility of the NIFTY 50."""
        return _compact(await client.get_index_data("INDIA VIX"))

    @tool
    async def get_market_breadth() -> Dict[str, Any]:
        """Advancing, declining and unchanged counts, as published by NSE.

        Covers every traded security, including bonds and SME stocks, so the
        counts are higher than those for mainboard stocks alone.
        """
        return await client.get_advances_declines()

    @tool
    async def get_fii_dii_activity() -> List[Dict[str, Any]]:
        """FII and DII cash market buying and selling for the latest session, in INR crore."""
        return await client.get_fii_dii_activity()

    @tool
    async def get_trading_holidays() -> List[Dict[str, Any]]:
        """This year's NSE equity market holidays, including past ones."""
        return await client.get_trading_holidays()

    # ------------------------------------------------------ movers and deals

    @tool
    async def get_top_gainers_losers(index: str = "NIFTY 50", limit: int = 10) -> Dict[str, Any]:
        """Top gainers and losers, at most 20 of each.

        index: NIFTY 50, NIFTY BANK, NIFTY NEXT 50, F&O or ALL.
        """
        return {
            "gainers": await client.get_top_gainers(limit, index),
            "losers": await client.get_top_losers(limit, index),
        }

    @tool
    async def get_most_active_securities(by: str = "volume", limit: int = 10) -> List[Dict[str, Any]]:
        """Most active NSE stocks by 'volume' (shares) or 'value' (INR)."""
        return await client.get_most_active(limit, by)

    @tool
    async def get_52week_high_low(limit: int = 25) -> Dict[str, Any]:
        """Stocks that hit a new 52-week high or low today, with the count NSE lists of each."""
        highs = await client.get_52week_high_low("high")
        lows = await client.get_52week_high_low("low")
        return {
            "high_count": len(highs),
            "low_count": len(lows),
            "highs": highs[:limit],
            "lows": lows[:limit],
        }

    async def large_deals(kind: str, symbol: str, limit: int) -> Dict[str, Any]:
        result = await client.get_large_deals(kind, symbol)
        return {
            "as_on_date": result["as_on_date"],
            "total": len(result["deals"]),
            "deals": result["deals"][:limit],
        }

    @tool
    async def get_bulk_deals(symbol: str = "", limit: int = 50) -> Dict[str, Any]:
        """Bulk deals from the latest published session, optionally for one stock."""
        return await large_deals("bulk", symbol, limit)

    @tool
    async def get_block_deals(symbol: str = "", limit: int = 50) -> Dict[str, Any]:
        """Block deals from the latest published session, optionally for one stock."""
        return await large_deals("block", symbol, limit)

    @tool
    async def get_pre_open_data(limit: int = 50) -> List[Dict[str, Any]]:
        """Pre-open session results by turnover, with the indicative equilibrium price (IEP)."""
        return await client.get_pre_open_data(limit)

    # ----------------------------------------------------------------- other

    @tool
    async def get_etfs(query: str = "", limit: int = 25) -> List[Dict[str, Any]]:
        """ETFs listed on NSE with price and NAV, filtered by symbol or asset, e.g. 'gold'."""
        return (await client.get_etfs(query))[:limit]

    @tool
    async def get_usdinr_futures_price() -> Dict[str, Any]:
        """Last traded price of the near-month USDINR future. This is not the spot rate."""
        return _compact(await client.get_currency_rate("USDINR"))

    # ------------------------------------------------------------- resources

    @resource("market://status")
    async def market_status() -> Dict[str, Any]:
        """Current market status for all NSE segments."""
        return _compact(await client.get_market_status())

    @resource("market://nifty50")
    async def nifty50() -> List[Dict[str, Any]]:
        """NIFTY 50 constituents with current prices."""
        return await client.get_index_constituents("NIFTY 50")

    @resource("market://banknifty")
    async def banknifty() -> List[Dict[str, Any]]:
        """NIFTY BANK constituents with current prices."""
        return await client.get_index_constituents("NIFTY BANK")

    @resource("market://indices")
    async def indices() -> List[Dict[str, Any]]:
        """All NSE indices with current values."""
        return [_compact(i) for i in await client.get_all_indices()]
