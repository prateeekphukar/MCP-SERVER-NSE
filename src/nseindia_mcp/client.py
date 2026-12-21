"""NSE India API Client with rate limiting and caching support.

This client handles NSE India's anti-bot protections by:
1. First visiting the homepage to collect session cookies
2. Using those cookies on all subsequent API calls
3. Refreshing cookies periodically to avoid expiry
4. Adding realistic browser headers to avoid detection
"""

import asyncio
import json
import logging
import time
from collections import deque
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union

import httpx

from .cache import api_cache
from .config import IndexConfig, ServerConfig
from .models import (
    CompanyInfo,
    CorporateAction,
    CurrencyData,
    FuturesData,
    HistoricalData,
    IndexData,
    MarketStatus,
    MarketStatusInfo,
    OptionsData,
    StockQuote,
)
from .utils import (
    clean_symbol,
    format_number,
    format_percentage,
    format_volume,
    get_nse_time,
    parse_date,
    parse_datetime,
)

_debug = logging.getLogger(__name__).debug

QUOTE_API = "/api/NextApi/apiClient/GetQuoteApi"

# Symbols whose options are index options
INDEX_OPTION_SYMBOLS = {"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50"}

# NSE silently returns only the latest 70 rows of history, so longer ranges
# are fetched in windows short enough to stay under that.
HISTORY_WINDOW_DAYS = 90

# Groups that NSE's gainers/losers feed is split into
MOVER_GROUPS = {
    "NIFTY 50": "NIFTY",
    "NIFTY BANK": "BANKNIFTY",
    "NIFTY NEXT 50": "NIFTYNEXT50",
    "F&O": "FOSec",
    "ALL": "allSec",
}


class NSEError(Exception):
    """NSE could not serve the request, or the request was invalid."""


class NSEEmptyResponse(NSEError):
    """NSE answered with {}, as it does for unknown symbols and retired endpoints."""


class NSEClient:
    """Client for accessing NSE India data.
    
    Usage:
        async with NSEClient() as client:
            quote = await client.get_quote("RELIANCE")
    """
    
    def __init__(self, config: Optional[ServerConfig] = None):
        self.config = config or ServerConfig()
        self.index_config = IndexConfig()
        self._client: Optional[httpx.AsyncClient] = None
        self._headers: Dict[str, str] = {}
        self._last_cookie_refresh: float = 0
        self._request_times: deque = deque()
        self._rate_lock = asyncio.Lock()
        self._cookie_lock = asyncio.Lock()
        self._semaphore = asyncio.Semaphore(self.config.MAX_CONCURRENT_REQUESTS)
        self._cookie_initialized: bool = False
    
    # ----------------------------------------------------------------
    # HTTP session / cookie management
    # ----------------------------------------------------------------
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client (does NOT call _refresh_cookies to avoid recursion).
        
        NOTE: http2 is DISABLED because NSE returns brotli-encoded responses
        that httpx's h1 transport cannot auto-decompress. We also do NOT send
        Accept-Encoding so NSE returns plain JSON.
        """
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self.config.REQUEST_TIMEOUT,
                http2=False,
                follow_redirects=True,
                verify=True,
            )
        return self._client
    
    async def _refresh_cookies(self) -> None:
        """Refresh NSE session cookies.
        
        NSE's homepage is behind Akamai Bot Manager which blocks simple
        HTTP requests with 403. However, NSE API endpoints work WITHOUT
        homepage cookies — they only need the cookies returned by a
        successful API call itself. So we first try the homepage, and if
        that fails (403), we hit a lightweight API endpoint (/api/marketStatus)
        to bootstrap cookies.
        """
        _debug("Refreshing NSE session cookies ...")
        client = await self._get_client()
        
        html_headers = {
            "User-Agent": self.config.USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        
        # Strategy 1: Visit /market-data/live-equity-market page.
        # The homepage (/) is blocked by Akamai with 403, but this page
        # returns 200 AND sets the critical 'nsit' cookie needed for derivative APIs.
        cookie_pages = [
            f"{self.config.NSE_BASE_URL}/market-data/live-equity-market",
            f"{self.config.NSE_BASE_URL}/option-chain",
            self.config.NSE_BASE_URL,
        ]
        
        for page_url in cookie_pages:
            try:
                resp = await client.get(page_url, headers=html_headers)
                new_cookies = dict(resp.cookies)
                if resp.status_code == 200 and new_cookies:
                    _debug(f"Got cookies from {page_url}: {list(new_cookies.keys())}")
                    break
                else:
                    _debug(f"{page_url} -> {resp.status_code}, cookies: {list(new_cookies.keys())}")
            except Exception as exc:
                _debug(f"Cookie page {page_url} failed: {exc}")
        
        self._last_cookie_refresh = time.time()
        self._cookie_initialized = True
    
    async def _ensure_cookies(self) -> None:
        """Make sure we have valid cookies before making an API call."""
        async with self._cookie_lock:
            age = time.time() - self._last_cookie_refresh
            if not self._cookie_initialized or age > self.config.COOKIE_REFRESH_INTERVAL:
                await self._refresh_cookies()
    
    async def _throttle(self) -> None:
        """Wait until another request fits in the rate limit window."""
        async with self._rate_lock:
            window = self.config.RATE_LIMIT_WINDOW
            while self._request_times and time.monotonic() - self._request_times[0] >= window:
                self._request_times.popleft()
            if len(self._request_times) >= self.config.RATE_LIMIT_REQUESTS:
                await asyncio.sleep(window - (time.monotonic() - self._request_times.popleft()))
            self._request_times.append(time.monotonic())
    
    def _get_headers(self) -> Dict[str, str]:
        """Build browser-like request headers.
        
        IMPORTANT: We intentionally do NOT include Accept-Encoding.
        NSE returns brotli-compressed responses when Accept-Encoding includes 'br',
        but httpx (h1) cannot auto-decompress brotli, resulting in garbled binary
        being returned from response.text. By omitting Accept-Encoding, NSE sends
        uncompressed JSON which parses correctly.
        """
        return {
            "User-Agent": self.config.USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": f"{self.config.NSE_BASE_URL}/",
            "X-Requested-With": "XMLHttpRequest",
            "Connection": "keep-alive",
            # NO Accept-Encoding — let NSE send uncompressed responses
            **self._headers,
        }
    
    # ----------------------------------------------------------------
    # Core request method
    # ----------------------------------------------------------------
    
    async def _send(self, endpoint: str, params: Optional[Dict]) -> httpx.Response:
        """Send a request, trying once more after a network or server error."""
        client = await self._get_client()
        for last_try in (False, True):
            await self._throttle()
            _debug(f"GET {endpoint}  params={params}")
            try:
                response = await client.get(
                    f"{self.config.NSE_BASE_URL}{endpoint}",
                    params=params,
                    headers=self._get_headers(),
                )
            except httpx.HTTPError as exc:
                if last_try:
                    raise NSEError(f"Could not reach NSE ({endpoint}): {exc!r}") from exc
            else:
                if last_try or not (response.status_code == 429 or response.status_code >= 500):
                    return response
            await asyncio.sleep(self.config.RETRY_DELAY)
    
    async def _request(
        self,
        endpoint: str,
        params: Optional[Dict] = None,
        cache_ttl: float = 1.0,
        _retry: int = 0,
    ) -> Any:
        """Make an API request with caching, rate limiting, cookies and retries.
        
        Returns the parsed JSON. Raises NSEError if NSE does not return usable
        data, so that a failure is never mistaken for an empty result.
        """
        cached_response = api_cache.get_response(endpoint, params)
        if cached_response is not None:
            _debug(f"Cache hit for {endpoint}")
            return cached_response
        
        await self._ensure_cookies()
        started = time.time()
        async with self._semaphore:
            response = await self._send(endpoint, params)
        _debug(f"  -> HTTP {response.status_code}  length={len(response.content)}")
        
        if response.status_code in (401, 403) and _retry < 1:
            # Cookie expired or blocked: refresh (once, if several calls hit this) and retry
            async with self._cookie_lock:
                if self._last_cookie_refresh <= started:
                    await self._refresh_cookies()
            return await self._request(endpoint, params, cache_ttl, _retry=_retry + 1)
        
        if response.status_code != 200:
            raise NSEError(f"NSE returned HTTP {response.status_code} for {endpoint}")
        try:
            data = json.loads(response.text)
        except ValueError as exc:
            raise NSEError(f"NSE returned a non-JSON response for {endpoint}") from exc
        if data == {}:
            raise NSEEmptyResponse(f"NSE returned an empty response for {endpoint}")
        
        api_cache.set_response(endpoint, data, params, ttl=cache_ttl)
        return data
    
    # ----------------------------------------------------------------
    # Lifecycle
    # ----------------------------------------------------------------
    
    async def close(self) -> None:
        """Close the HTTP client and release resources."""
        if self._client:
            await self._client.aclose()
            self._client = None
    
    async def __aenter__(self) -> "NSEClient":
        return self
    
    async def __aexit__(self, *args) -> None:
        await self.close()
    
    # ================================================================
    #                     EQUITY DATA
    # ================================================================
    
    async def _resolve_symbol(self, symbol: str) -> Tuple[str, str, str]:
        """Return (symbol, series, market type), raising NSEError if it is unknown.
        
        Most stocks trade in series EQ, but SME and trade-to-trade stocks do not.
        """
        symbol = clean_symbol(symbol)
        if not symbol:
            raise NSEError("A stock symbol is required")
        meta = await self._request(
            QUOTE_API,
            params={"functionName": "getMetaData", "symbol": symbol},
            cache_ttl=self.config.CACHE_TTL_FUNDAMENTAL,
        )
        if not meta.get("symbol"):
            raise NSEError(f"Unknown NSE symbol: {symbol}")
        series = meta.get("activeSeries") or []
        if not series:
            raise NSEError(f"{symbol} has no actively traded series on NSE")
        return symbol, "EQ" if "EQ" in series else series[0], meta.get("marketType") or "N"
    
    async def _get_symbol_data(self, symbol: str) -> Dict:
        """Fetch the full quote page data for a stock."""
        symbol, series, market_type = await self._resolve_symbol(symbol)
        data = await self._request(
            QUOTE_API,
            params={
                "functionName": "getSymbolData",
                "marketType": market_type,
                "series": series,
                "symbol": symbol,
            },
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        if not data.get("equityResponse"):
            raise NSEError(f"NSE returned no quote for {symbol}")
        return data["equityResponse"][0]
    
    async def get_quote(self, symbol: str) -> StockQuote:
        """Get real-time quote for a stock, including delivery and market depth."""
        data = await self._get_symbol_data(symbol)
        meta, trade = data["metaData"], data["tradeInfo"]
        price, book = data["priceInfo"], data["orderBook"]
        
        def depth(side: str) -> List[Dict]:
            levels = [
                {"price": book.get(f"{side}Price{i}"), "quantity": book.get(f"{side}Quantity{i}")}
                for i in range(1, 6)
            ]
            return [level for level in levels if level["quantity"]]
        
        return StockQuote(
            symbol=meta["symbol"],
            company_name=meta.get("companyName"),
            last_price=format_number(trade.get("lastPrice")),
            previous_close=format_number(meta.get("previousClose")),
            change=format_number(meta.get("change")),
            percent_change=format_percentage(meta.get("pChange")),
            volume=format_volume(trade.get("totalTradedVolume")),
            open=format_number(meta.get("open")),
            high=format_number(meta.get("dayHigh")),
            low=format_number(meta.get("dayLow")),
            close=format_number(meta.get("closePrice")) or None,  # 0 until the close
            vwap=format_number(meta.get("averagePrice")),
            total_traded_value=format_number(trade.get("totalTradedValue")),
            total_traded_quantity=format_volume(trade.get("totalTradedVolume")),
            delivery_quantity=format_volume(trade.get("deliveryquantity")),
            delivery_percent=format_percentage(trade.get("deliveryToTradedQuantity")),
            best_5_buy=depth("buy"),
            best_5_sell=depth("sell"),
            total_buy_quantity=format_volume(book.get("totalBuyQuantity")),
            total_sell_quantity=format_volume(book.get("totalSellQuantity")),
            year_high=format_number(price.get("yearHigh")),
            year_low=format_number(price.get("yearLow")),
            price_band=price.get("priceBand"),
            tick_size=format_number(price.get("tickSize")),
            last_update_time=data.get("lastUpdateTime"),
            timestamp=parse_datetime(data.get("lastUpdateTime")),
        )
    
    async def get_multiple_quotes(self, symbols: List[str]) -> List[StockQuote]:
        """Get quotes for multiple stocks concurrently. Raises if any of them fails."""
        return list(await asyncio.gather(*(self.get_quote(s) for s in symbols)))
    
    # ================================================================
    #                     INDEX DATA
    # ================================================================
    
    async def get_all_indices(self) -> List[IndexData]:
        """Get data for all indices.
        
        NSE endpoint: /api/allIndices
        """
        data = await self._request("/api/allIndices", cache_ttl=self.config.CACHE_TTL_INDEX)
        return [
            IndexData(
                name=idx["index"],
                value=format_number(idx.get("last")),
                change=format_number(idx.get("variation")),
                percent_change=format_percentage(idx.get("percentChange")),
                previous_close=format_number(idx.get("previousClose")),
                open=format_number(idx.get("open")),
                high=format_number(idx.get("high")),
                low=format_number(idx.get("low")),
                category=idx.get("key"),
                advances=format_volume(idx.get("advances")),
                declines=format_volume(idx.get("declines")),
                # NSE sends 0 where a ratio does not apply, e.g. for INDIA VIX
                pe_ratio=format_number(idx.get("pe")) or None,
                pb_ratio=format_number(idx.get("pb")) or None,
                dividend_yield=format_number(idx.get("dy")) or None,
                timestamp=parse_datetime(f"{data.get('timestamp')}:00"),
            )
            for idx in data["data"]
        ]
    
    async def get_index_data(self, index_name: str) -> IndexData:
        """Get real-time data for a specific index by filtering allIndices."""
        all_idx = await self.get_all_indices()
        wanted = index_name.strip().upper()
        for idx in all_idx:
            if idx.name.upper() == wanted:
                return idx
        similar = [idx.name for idx in all_idx if wanted in idx.name.upper()][:10]
        hint = f" Did you mean: {', '.join(similar)}?" if similar else ""
        raise NSEError(f"Unknown NSE index: {index_name}.{hint}")
    
    async def get_index_constituents(self, index_name: str) -> List[Dict]:
        """Get the stocks in an index with their current prices.
        
        NSE endpoint: /api/equity-stock-indices?index=NIFTY%2050
        """
        index = await self.get_index_data(index_name)
        data = await self._request(
            "/api/equity-stock-indices",
            params={"index": index.name},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        return [
            {
                "symbol": i["symbol"],
                "ltp": format_number(i.get("lastPrice")),
                "change": format_number(i.get("change")),
                "percent_change": format_percentage(i.get("pChange")),
                "open": format_number(i.get("open")),
                "high": format_number(i.get("dayHigh")),
                "low": format_number(i.get("dayLow")),
                "volume": format_volume(i.get("totalTradedVolume")),
                "year_high": format_number(i.get("yearHigh")),
                "year_low": format_number(i.get("yearLow")),
            }
            for i in data.get("data", [])
            if i.get("symbol") != index.name  # the first row is the index itself
        ]
    
    async def get_market_status(self) -> MarketStatusInfo:
        """Get market status as reported by NSE, so holidays are handled.
        
        NSE endpoint: /api/marketStatus
        """
        data = await self._request("/api/marketStatus", cache_ttl=self.config.CACHE_TTL_REALTIME)
        states = [s for s in data["marketState"] if s.get("market") and s.get("marketStatus")]
        equity = next((s for s in states if s["market"] == "Capital Market"), None)
        if equity is None:
            raise NSEError("NSE did not report an equity market status")
        
        status_map = {
            "open": MarketStatus.OPEN,
            "close": MarketStatus.CLOSED,
            "closed": MarketStatus.CLOSED,
            "preopen": MarketStatus.PRE_OPEN,
        }
        key = equity["marketStatus"].lower().replace("-", "").replace(" ", "")
        return MarketStatusInfo(
            market="NSE Equity",
            status=status_map.get(key, MarketStatus.NO_DATA),
            trading_time=equity.get("tradeDate"),
            remarks=equity.get("marketStatusMessage"),
            segments=[
                {"market": s["market"], "status": s["marketStatus"], "trade_date": s.get("tradeDate")}
                for s in states
            ],
            pre_open_start="09:00:00",
            pre_open_end="09:15:00",
            market_open="09:15:00",
            market_close="15:30:00",
            post_close="15:40:00",
        )
    
    # ================================================================
    #                     DERIVATIVES DATA
    # ================================================================
    
    async def get_expiry_dates(self, symbol: str) -> List[str]:
        """Get option expiry dates, nearest first, e.g. '29-Dec-2026'."""
        symbol = clean_symbol(symbol)
        try:
            data = await self._request(
                "/api/option-chain-contract-info",
                params={"symbol": symbol},
                cache_ttl=self.config.CACHE_TTL_FUNDAMENTAL,
            )
        except NSEEmptyResponse:
            data = {}
        expiries = data.get("expiryDates")
        if not expiries:
            raise NSEError(f"No options are listed for {symbol}")
        return sorted(expiries, key=parse_date)
    
    async def get_option_chain(self, symbol: str, expiry: Optional[str] = None) -> Dict:
        """Get the option chain for one expiry (the nearest by default).
        
        NSE endpoint: /api/option-chain-v3?type=Indices&symbol=NIFTY&expiry=29-Dec-2026
        OI and volume are in contracts, as NSE reports them.
        """
        symbol = clean_symbol(symbol)
        expiries = await self.get_expiry_dates(symbol)
        if expiry and expiry not in expiries:
            raise NSEError(f"{expiry} is not an expiry for {symbol}. Use one of: {', '.join(expiries)}")
        expiry = expiry or expiries[0]
        
        data = await self._request(
            "/api/option-chain-v3",
            params={
                "type": "Indices" if symbol in INDEX_OPTION_SYMBOLS else "Equity",
                "symbol": symbol,
                "expiry": expiry,
            },
            cache_ttl=self.config.CACHE_TTL_OPTION_CHAIN,
        )
        records = data.get("records") or {}
        if not records.get("data"):
            raise NSEError(f"NSE returned no option chain for {symbol} {expiry}")
        
        def side(contract: Dict) -> Dict:
            return {
                "ltp": format_number(contract.get("lastPrice")),
                "change": format_number(contract.get("change")),
                "oi": format_volume(contract.get("openInterest")) or 0,
                "change_in_oi": format_volume(contract.get("changeinOpenInterest")) or 0,
                "volume": format_volume(contract.get("totalTradedVolume")) or 0,
                "iv": format_number(contract.get("impliedVolatility")) or None,  # 0 = not available
                "bid_price": format_number(contract.get("buyPrice1")),
                "bid_quantity": format_volume(contract.get("buyQuantity1")),
                "ask_price": format_number(contract.get("sellPrice1")),
                "ask_quantity": format_volume(contract.get("sellQuantity1")),
            }
        
        strikes = []
        for row in records["data"]:
            strike: Dict[str, Any] = {"strike_price": format_number(row["strikePrice"])}
            # NSE pads missing contracts with an all-zero entry
            for key in ("CE", "PE"):
                if (row.get(key) or {}).get("strikePrice"):
                    strike[key.lower()] = side(row[key])
            strikes.append(strike)
        
        return {
            "symbol": symbol,
            "underlying_value": format_number(records.get("underlyingValue")),
            "expiry": expiry,
            "expiry_dates": expiries,
            "timestamp": records.get("timestamp"),
            "strikes": sorted(strikes, key=lambda s: s["strike_price"]),
        }
    
    async def _get_derivatives_data(self, symbol: str) -> Dict:
        """Fetch derivatives data using NSE's NextApi.
        
        NSE has migrated derivative data to a new internal API:
        /api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolDerivativesData&symbol=SYMBOL
        
        The old /api/quote-derivative endpoint returns empty stocks[] arrays.
        """
        data = await self._request(
            QUOTE_API,
            params={"functionName": "getSymbolDerivativesData", "symbol": clean_symbol(symbol)},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        if not data.get("data"):
            raise NSEError(f"No futures or options are listed for {symbol}")
        return data
    
    async def get_futures_data(
        self,
        symbol: str,
        expiry: Optional[str] = None,
    ) -> List[FuturesData]:
        """Get futures data for a symbol.
        
        Uses NSE's NextApi endpoint which returns both futures and options in a 'data' array.
        Each item has instrumentType, expiryDate, strikePrice, lastPrice, etc.
        """
        symbol = clean_symbol(symbol)
        futures_list: List[FuturesData] = []
        
        data = await self._get_derivatives_data(symbol)
        
        for item in data.get("data", []):
            inst_type = item.get("instrumentType", "")
        
            # Filter only futures (FUTSTK, FUTIDX)
            if "FUT" not in inst_type:
                continue
        
            if expiry and item.get("expiryDate") != expiry:
                continue
        
            futures_list.append(FuturesData(
                symbol=symbol,
                instrument_type=inst_type,
                expiry_date=item.get("expiryDate", ""),
                last_price=format_number(item.get("lastPrice")),
                change=format_number(item.get("change")),
                percent_change=format_percentage(item.get("pchange")),
                previous_close=format_number(item.get("prevClose")),
                open=format_number(item.get("openPrice")),
                high=format_number(item.get("highPrice")),
                low=format_number(item.get("lowPrice")),
                volume=format_volume(item.get("totalTradedVolume")) or 0,
                oi=format_volume(item.get("openInterest")) or 0,
                oi_change=format_volume(item.get("changeinOpenInterest")) or 0,
                total_traded_value=format_number(item.get("totalTurnover")) or 0.0,
                timestamp=parse_datetime(data.get("timestamp")),
            ))
        
        return futures_list
    
    async def get_options_data(
        self,
        symbol: str,
        expiry: Optional[str] = None,
        strike: Optional[float] = None,
        option_type: Optional[str] = None,
    ) -> List[OptionsData]:
        """Get options data for a symbol using NextApi."""
        symbol = clean_symbol(symbol)
        options_list: List[OptionsData] = []
        
        data = await self._get_derivatives_data(symbol)
        
        for item in data.get("data", []):
            inst_type = item.get("instrumentType", "")
        
            # Filter only options (OPTSTK, OPTIDX)
            if "OPT" not in inst_type:
                continue
        
            if expiry and item.get("expiryDate") != expiry:
                continue
            sp = format_number(str(item.get("strikePrice", "")).strip())
            if strike and sp != strike:
                continue
            opt_t = item.get("optionType", "")
            if option_type and opt_t != option_type:
                continue
        
            options_list.append(OptionsData(
                symbol=symbol,
                instrument_type=inst_type,
                expiry_date=item.get("expiryDate", ""),
                strike_price=sp or 0.0,
                option_type=opt_t,
                last_price=format_number(item.get("lastPrice")),
                change=format_number(item.get("change")),
                percent_change=format_percentage(item.get("pchange")),
                previous_close=format_number(item.get("prevClose")),
                open=format_number(item.get("openPrice")),
                high=format_number(item.get("highPrice")),
                low=format_number(item.get("lowPrice")),
                volume=format_volume(item.get("totalTradedVolume")) or 0,
                oi=format_volume(item.get("openInterest")) or 0,
                oi_change=format_volume(item.get("changeinOpenInterest")) or 0,
                total_traded_value=format_number(item.get("totalTurnover")) or 0.0,
                timestamp=parse_datetime(data.get("timestamp")),
            ))
        
        return options_list
    
    async def get_nifty_futures(self) -> List[FuturesData]:
        """Get NIFTY futures data."""
        return await self.get_futures_data("NIFTY")
    
    async def get_nifty_options(
        self,
        expiry: Optional[str] = None,
        strike: Optional[float] = None,
        option_type: Optional[str] = None,
    ) -> List[OptionsData]:
        """Get NIFTY options data."""
        return await self.get_options_data("NIFTY", expiry, strike, option_type)
    
    # ================================================================
    #                     HISTORICAL DATA
    # ================================================================
    
    async def _get_history(
        self,
        endpoint: str,
        params: Dict[str, str],
        start_date: Optional[Union[str, date]],
        end_date: Optional[Union[str, date]],
        days: Optional[int],
    ) -> List[Dict]:
        """Fetch raw history rows for a date range, one window at a time."""
        def to_date(value: Union[str, date]) -> date:
            parsed = parse_date(value) if isinstance(value, str) else value
            if parsed is None:
                raise NSEError(f"Invalid date: {value}. Use YYYY-MM-DD or DD-MM-YYYY")
            return parsed

        end = to_date(end_date) if end_date else get_nse_time().date()
        if start_date:
            start = to_date(start_date)
        else:
            start = end - timedelta(days=days or self.config.DEFAULT_HISTORICAL_DAYS)
        if start > end:
            raise NSEError(f"Start date {start} is after end date {end}")
        if (end - start).days > self.config.MAX_HISTORICAL_DAYS:
            raise NSEError(f"At most {self.config.MAX_HISTORICAL_DAYS} days of history per request")

        rows: List[Dict] = []
        while start <= end:
            window_end = min(start + timedelta(days=HISTORY_WINDOW_DAYS - 1), end)
            data = await self._request(
                endpoint,
                params={
                    **params,
                    "from": start.strftime("%d-%m-%Y"),
                    "to": window_end.strftime("%d-%m-%Y"),
                },
                cache_ttl=self.config.CACHE_TTL_HISTORICAL,
            )
            rows.extend(data.get("data") or [])
            start = window_end + timedelta(days=1)
        return rows

    async def get_historical_data(
        self,
        symbol: str,
        start_date: Optional[Union[str, date]] = None,
        end_date: Optional[Union[str, date]] = None,
        days: Optional[int] = None,
    ) -> List[HistoricalData]:
        """Get daily price history for a stock, oldest first.

        NSE endpoint: /api/historicalOR/cm/equity?symbol=SYM&series=["EQ"]&from=DD-MM-YYYY&to=DD-MM-YYYY
        """
        symbol, series, _ = await self._resolve_symbol(symbol)
        rows = await self._get_history(
            "/api/historicalOR/cm/equity",
            {"symbol": symbol, "series": json.dumps([series])},
            start_date, end_date, days,
        )
        history = [
            HistoricalData(
                symbol=symbol,
                date=parse_date(item["CH_TIMESTAMP"]),
                open=format_number(item.get("CH_OPENING_PRICE")),
                high=format_number(item.get("CH_TRADE_HIGH_PRICE")),
                low=format_number(item.get("CH_TRADE_LOW_PRICE")),
                close=format_number(item.get("CH_CLOSING_PRICE")),
                volume=format_volume(item.get("CH_TOT_TRADED_QTY")),
                vwap=format_number(item.get("VWAP")),
                total_traded_value=format_number(item.get("CH_TOT_TRADED_VAL")),
                number_of_trades=format_volume(item.get("CH_TOTAL_TRADES")),
            )
            for item in rows
        ]
        return sorted(history, key=lambda h: h.date)

    async def get_historical_index_data(
        self,
        index_name: str,
        days: Optional[int] = None,
        start_date: Optional[Union[str, date]] = None,
        end_date: Optional[Union[str, date]] = None,
    ) -> List[HistoricalData]:
        """Get daily history for an index, oldest first.

        NSE endpoint: /api/historicalOR/indicesHistory?indexType=INDEX&from=DD-MM-YYYY&to=DD-MM-YYYY
        """
        name = (await self.get_index_data(index_name)).name
        rows = await self._get_history(
            "/api/historicalOR/indicesHistory", {"indexType": name}, start_date, end_date, days
        )
        history = [
            HistoricalData(
                symbol=name,
                date=parse_date(item["EOD_TIMESTAMP"]),
                open=format_number(item.get("EOD_OPEN_INDEX_VAL")),
                high=format_number(item.get("EOD_HIGH_INDEX_VAL")),
                low=format_number(item.get("EOD_LOW_INDEX_VAL")),
                close=format_number(item.get("EOD_CLOSE_INDEX_VAL")),
                volume=format_volume(item.get("HIT_TRADED_QTY")),
            )
            for item in rows
        ]
        return sorted(history, key=lambda h: h.date)

    # ================================================================
    #                     COMPANY DATA
    # ================================================================

    async def get_company_info(self, symbol: str) -> CompanyInfo:
        """Get company information."""
        data = await self._get_symbol_data(symbol)
        meta, info = data["metaData"], data["secInfo"]
        return CompanyInfo(
            symbol=meta["symbol"],
            company_name=meta.get("companyName"),
            industry=info.get("basicIndustry"),
            sector=info.get("sector"),
            listing_date=(info.get("listingDate") or "").split(" ")[0] or None,
            isin=meta.get("isinCode"),
            face_value=format_number(data["tradeInfo"].get("faceValue")),
        )

    async def get_corporate_actions(
        self,
        symbol: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
    ) -> List[CorporateAction]:
        """Get corporate actions for a symbol.

        NSE endpoint: /api/corporates-corporateActions?index=equities&symbol=SYMBOL
        """
        symbol, _, _ = await self._resolve_symbol(symbol)
        params = {"index": "equities", "symbol": symbol}
        if from_date:
            params["from_date"] = from_date
        if to_date:
            params["to_date"] = to_date

        def day(value: Optional[str]) -> Optional[str]:
            return None if value == "-" else value

        items = await self._request(
            "/api/corporates-corporateActions",
            params=params,
            cache_ttl=self.config.CACHE_TTL_FUNDAMENTAL,
        )
        return [
            CorporateAction(
                symbol=symbol,
                company_name=item.get("comp"),
                purpose=item.get("subject"),
                ex_date=day(item.get("exDate")),
                record_date=day(item.get("recDate")),
                bc_start_date=day(item.get("bcStartDate")),
                bc_end_date=day(item.get("bcEndDate")),
            )
            for item in items
        ]

    # ================================================================
    #                     MARKET DATA (Movers / Breadth / Deals)
    # ================================================================

    async def _get_movers(self, kind: str, limit: int, index: str) -> List[Dict]:
        """NSE endpoint: /api/live-analysis-variations?index=gainers (or 'loosers')."""
        group = MOVER_GROUPS.get(index.strip().upper())
        if group is None:
            raise NSEError(f"Unknown group: {index}. Use one of: {', '.join(MOVER_GROUPS)}")
        data = await self._request(
            "/api/live-analysis-variations",
            params={"index": kind},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        movers = [
            {
                "symbol": item["symbol"],
                "ltp": format_number(item["ltp"]),
                "change": format_number(item["ltp"] - item["prev_price"]),
                "percent_change": format_percentage(item["perChange"]),
                "volume": format_volume(item.get("trade_quantity")),
            }
            for item in data[group]["data"]
        ]
        if kind == "gainers":
            gainers = [m for m in movers if m["percent_change"] > 0]
            return sorted(gainers, key=lambda m: m["percent_change"], reverse=True)[:limit]
        losers = [m for m in movers if m["percent_change"] < 0]
        return sorted(losers, key=lambda m: m["percent_change"])[:limit]

    async def get_top_gainers(self, limit: int = 10, index: str = "NIFTY 50") -> List[Dict]:
        """Get top gaining stocks in a group from MOVER_GROUPS. NSE lists at most 20."""
        return await self._get_movers("gainers", limit, index)

    async def get_top_losers(self, limit: int = 10, index: str = "NIFTY 50") -> List[Dict]:
        """Get top losing stocks in a group from MOVER_GROUPS. NSE lists at most 20."""
        return await self._get_movers("loosers", limit, index)  # NSE's spelling

    async def get_most_active(self, limit: int = 10, by: str = "volume") -> List[Dict]:
        """Get the most active NSE stocks by 'volume' or 'value'.

        NSE endpoint: /api/live-analysis-most-active-securities?index=volume
        """
        if by not in ("volume", "value"):
            raise NSEError("'by' must be 'volume' or 'value'")
        data = await self._request(
            "/api/live-analysis-most-active-securities",
            params={"index": by},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        return [
            {
                "symbol": a["symbol"],
                "ltp": format_number(a.get("lastPrice")),
                "percent_change": format_percentage(a.get("pChange")),
                "volume": format_volume(a.get("totalTradedVolumecsv")),
                "turnover": format_number(a.get("totalTradedValuecsv")),
            }
            for a in data["data"][:limit]
        ]

    async def get_advances_declines(self) -> Dict:
        """Get live market breadth across all traded securities, including bonds.

        NSE endpoint: /api/live-analysis-advance
        """
        data = await self._request(
            "/api/live-analysis-advance", cache_ttl=self.config.CACHE_TTL_REALTIME
        )
        count = data["advance"]["count"]
        return {
            "advances": count["Advances"],
            "declines": count["Declines"],
            "unchanged": count["Unchange"],
            "total": count["Total"],
            "timestamp": data.get("timestamp"),
        }

    async def get_52week_high_low(self, kind: str = "high") -> List[Dict]:
        """Get stocks that hit a new 52-week 'high' or 'low' today."""
        if kind not in ("high", "low"):
            raise NSEError("'kind' must be 'high' or 'low'")
        data = await self._request(
            f"/api/live-analysis-data-52week{kind}stock", cache_ttl=self.config.CACHE_TTL_REALTIME
        )
        return [
            {
                "symbol": item["symbol"],
                "company_name": item.get("comapnyName"),  # NSE's spelling
                "ltp": format_number(item.get("ltp")),
                "percent_change": format_percentage(item.get("pChange")),
                "new_level": format_number(item.get("new52WHL")),
                "previous_level": format_number(item.get("prev52WHL")),
                "previous_level_date": item.get("prevHLDate"),
            }
            for item in data["data"]
        ]

    async def get_large_deals(self, kind: str, symbol: Optional[str] = None) -> Dict:
        """Get the latest session's 'bulk' or 'block' deals, optionally for one stock.

        NSE endpoint: /api/snapshot-capital-market-largedeal
        """
        if kind not in ("bulk", "block"):
            raise NSEError("'kind' must be 'bulk' or 'block'")
        data = await self._request("/api/snapshot-capital-market-largedeal", cache_ttl=60.0)
        symbol = clean_symbol(symbol)
        return {
            "as_on_date": data.get("as_on_date"),
            "deals": [
                {
                    "symbol": d["symbol"],
                    "company_name": d.get("name"),
                    "client": d.get("clientName"),
                    "side": d.get("buySell"),
                    "quantity": format_volume(d.get("qty")),
                    "price": format_number(d.get("watp")),
                }
                for d in data[f"{kind.upper()}_DEALS_DATA"]
                if not symbol or d["symbol"] == symbol
            ],
        }

    async def get_pre_open_data(self, limit: int = 50) -> List[Dict]:
        """Get pre-open session results, largest turnover first.

        NSE endpoint: /api/market-data-pre-open?key=ALL
        """
        data = await self._request(
            "/api/market-data-pre-open",
            params={"key": "ALL"},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        stocks = sorted(
            (item["metadata"] for item in data["data"]),
            key=lambda m: m.get("totalTurnover") or 0,
            reverse=True,
        )
        return [
            {
                "symbol": m["symbol"],
                "iep": format_number(m.get("iep")),
                "change": format_number(m.get("change")),
                "percent_change": format_percentage(m.get("pChange")),
                "previous_close": format_number(m.get("previousClose")),
                "quantity": format_volume(m.get("finalQuantity")),
                "turnover": format_number(m.get("totalTurnover")),
            }
            for m in stocks[:limit]
        ]

    async def get_fii_dii_activity(self) -> List[Dict]:
        """Get FII and DII cash market activity for the latest session, in INR crore."""
        data = await self._request("/api/fiidiiTradeReact", cache_ttl=60.0)
        return [
            {
                "category": item["category"],
                "date": item.get("date"),
                "buy_value": format_number(item.get("buyValue")),
                "sell_value": format_number(item.get("sellValue")),
                "net_value": format_number(item.get("netValue")),
            }
            for item in data
        ]

    async def get_trading_holidays(self) -> List[Dict]:
        """Get this year's equity market holidays."""
        data = await self._request(
            "/api/holiday-master",
            params={"type": "trading"},
            cache_ttl=self.config.CACHE_TTL_FUNDAMENTAL,
        )
        return [
            {"date": h["tradingDate"], "day": h["weekDay"], "description": h["description"]}
            for h in data["CM"]
        ]

    # ================================================================
    #                     ETF DATA
    # ================================================================

    async def get_etfs(self, query: Optional[str] = None) -> List[Dict]:
        """Get ETFs listed on NSE, optionally filtered by symbol or underlying asset.

        NSE endpoint: /api/etf
        """
        data = await self._request("/api/etf", cache_ttl=60.0)
        wanted = (query or "").strip().upper()
        return [
            {
                "symbol": e["symbol"],
                "underlying": e.get("assets"),
                "ltp": format_number(e.get("ltP")),
                "change": format_number(e.get("chn")),
                "percent_change": format_percentage(e.get("per")),
                "nav": format_number(e.get("nav")),
                "volume": format_volume(e.get("qty")),
            }
            for e in data["data"]
            if wanted in f"{e['symbol']} {e.get('assets')}".upper()
        ]

    # ================================================================
    #                     CURRENCY DATA
    # ================================================================

    async def get_currency_rate(self, pair: str = "USDINR") -> CurrencyData:
        """Get the last traded near-month currency future.

        This is a futures price, not the spot rate. NSE only publishes USDINR here,
        under the 'currencyfuture' entry of /api/marketStatus.
        """
        data = await self._request("/api/marketStatus", cache_ttl=self.config.CACHE_TTL_REALTIME)
        for state in data["marketState"]:
            if state.get("market") == "currencyfuture" and state.get("underlying") == pair.upper():
                return CurrencyData(
                    pair=pair.upper(),
                    last_price=format_number(state.get("last"), 4),
                    expiry_date=state.get("expiryDate"),
                    timestamp=parse_datetime(f"{state.get('updated_time')}:00"),
                )
        raise NSEError(f"NSE does not publish a rate for {pair}. Only USDINR is available")

    # ================================================================
    #                     SEARCH
    # ================================================================

    async def search_symbols(self, query: str) -> List[Dict]:
        """Search for stocks by name or symbol.

        NSE endpoint: /api/NextApi/globalSearch/equity?symbol=QUERY
        """
        data = await self._request(
            "/api/NextApi/globalSearch/equity",
            params={"symbol": query.strip()},
            cache_ttl=60.0,
        )
        return [
            {
                "symbol": item["symbol"],
                "company_name": item.get("companyName"),
                "series": item.get("series"),
            }
            for item in data.get("data") or []
        ]

    async def get_symbol_info(self, symbol: str) -> Dict:
        """Get comprehensive symbol information (quote + company + history)."""
        history = await self.get_historical_data(symbol, days=30)
        actions = await self.get_corporate_actions(symbol)
        return {
            "symbol": clean_symbol(symbol),
            "quote": (await self.get_quote(symbol)).to_dict(),
            "company_info": (await self.get_company_info(symbol)).to_dict(),
            "historical_data": [h.to_dict() for h in history],
            "corporate_actions": [a.to_dict() for a in actions],
        }
