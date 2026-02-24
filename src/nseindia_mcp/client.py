"""NSE India API Client with rate limiting and caching support.

This client handles NSE India's anti-bot protections by:
1. First visiting the homepage to collect session cookies
2. Using those cookies on all subsequent API calls
3. Refreshing cookies periodically to avoid expiry
4. Adding realistic browser headers to avoid detection
"""

import asyncio
import httpx
import json
import time
import re
import sys
from typing import Optional, Dict, Any, List, Union
from datetime import datetime, date, timedelta

from .config import ServerConfig, IndexConfig
from .models import (
    StockQuote, IndexData, FuturesData, OptionsData,
    HistoricalData, CompanyInfo, CorporateAction,
    MutualFundData, CurrencyData, MarketStatusInfo, MarketStatus
)
from .cache import data_cache, api_cache, historical_cache
from .utils import (
    clean_symbol, parse_date, parse_datetime,
    format_number, format_percentage, format_volume,
    calculate_change, calculate_percentage_change,
    get_market_session, is_market_open
)

# Enable debug logging to stderr so it doesn't interfere with JSON output
DEBUG = True

def _debug(msg: str) -> None:
    """Print debug message to stderr"""
    if DEBUG:
        print(f"[DEBUG] {msg}", file=sys.stderr)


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
        self._cookies: Dict[str, str] = {}
        self._headers: Dict[str, str] = {}
        self._last_cookie_refresh: float = 0
        self._request_count: int = 0
        self._request_window: float = time.time()
        self._lock = asyncio.Lock()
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
                resp = await client.get(page_url, headers=html_headers, cookies=self._cookies)
                new_cookies = dict(resp.cookies)
                self._cookies.update(new_cookies)
                if resp.status_code == 200 and new_cookies:
                    _debug(f"Got cookies from {page_url}: {list(new_cookies.keys())}")
                    break
                else:
                    _debug(f"{page_url} -> {resp.status_code}, cookies: {list(new_cookies.keys())}")
            except Exception as exc:
                _debug(f"Cookie page {page_url} failed: {exc}")
        
        self._last_cookie_refresh = time.time()
        self._cookie_initialized = True
        _debug(f"Final cookies: {list(self._cookies.keys())}")
    
    async def _ensure_cookies(self) -> None:
        """Make sure we have valid cookies before making an API call."""
        if not self._cookie_initialized:
            await self._refresh_cookies()
        elif time.time() - self._last_cookie_refresh > self.config.COOKIE_REFRESH_INTERVAL:
            await self._refresh_cookies()
    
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
            "Referer": "https://www.nseindia.com/",
            "X-Requested-With": "XMLHttpRequest",
            "Connection": "keep-alive",
            # NO Accept-Encoding — let NSE send uncompressed responses
            **self._headers,
        }
    
    # ----------------------------------------------------------------
    # Core request method
    # ----------------------------------------------------------------
    
    async def _request(
        self,
        endpoint: str,
        params: Optional[Dict] = None,
        cache_ttl: float = 1.0,
        _retry: int = 0,
    ) -> Optional[Dict]:
        """Make an API request with caching, cookie handling and retry logic.
        
        Args:
            endpoint: The API path, e.g. "/api/quote-equity"
            params: Optional query parameters
            cache_ttl: Number of seconds to cache the response
            _retry: Internal retry counter (max 1 retry after cookie refresh)
        
        Returns:
            Parsed JSON dict, or dict with "error" key on failure.
        """
        # --- check cache first ---
        cached_response = api_cache.get_response(endpoint, params)
        if cached_response:
            _debug(f"Cache hit for {endpoint}")
            return cached_response
        
        # --- ensure we have cookies ---
        await self._ensure_cookies()
        
        client = await self._get_client()
        url = f"{self.config.NSE_BASE_URL}{endpoint}"
        _debug(f"GET {url}  params={params}")
        
        try:
            response = await client.get(
                url,
                params=params,
                headers=self._get_headers(),
                cookies=self._cookies,
            )
            _debug(f"  -> HTTP {response.status_code}  content-type={response.headers.get('content-type')}  length={len(response.content)}")
            
            # Accumulate any new cookies from this response
            if response.cookies:
                self._cookies.update(dict(response.cookies))
            
            if response.status_code == 200:
                # Try parsing JSON — use response.text which handles decoding
                body_text = response.text.strip()
                if not body_text or body_text in ('{}', '[]', ''):
                    _debug(f"  -> Empty or trivial body: {body_text[:50]}")
                    return {"error": "Empty response"}
                
                try:
                    import json as _json
                    data = _json.loads(body_text)
                except Exception as parse_err:
                    _debug(f"  -> JSON parse failed: {parse_err}")
                    _debug(f"  -> Body preview: {body_text[:200]}")
                    return {"error": "Non-JSON response", "raw": body_text[:500]}
                
                # Cache successful response
                api_cache.set_response(endpoint, data, params, ttl=cache_ttl)
                return data
            
            elif response.status_code in (401, 403):
                # Cookie expired or blocked — refresh and retry once
                if _retry < 1:
                    _debug("  -> Got 401/403, refreshing cookies and retrying ...")
                    await self._refresh_cookies()
                    return await self._request(endpoint, params, cache_ttl, _retry=_retry + 1)
                else:
                    _debug("  -> Retry exhausted after 401/403")
                    return {"error": f"HTTP {response.status_code} after retry"}
            
            else:
                _debug(f"  -> Unexpected status {response.status_code}")
                return {"error": f"HTTP {response.status_code}"}
        
        except Exception as exc:
            _debug(f"  -> Request exception: {exc}")
            return {"error": str(exc)}
    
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
    
    async def get_quote(self, symbol: str) -> Optional[StockQuote]:
        """Get real-time quote for a stock.
        
        NSE endpoint: /api/quote-equity?symbol=SYMBOL
        The response JSON has top-level keys: info, metadata, priceInfo,
        industryInfo, preOpenMarket, etc.
        """
        symbol = clean_symbol(symbol)
        if not symbol:
            return None
        
        # Check local cache
        cache_key = f"quote:{symbol}"
        cached = data_cache.get(cache_key)
        if cached:
            return cached
        
        data = await self._request(
            "/api/quote-equity",
            params={"symbol": symbol},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        
        if not data or "error" in data:
            return None
        
        try:
            # NSE returns priceInfo at top level
            price = data.get("priceInfo", {})
            info = data.get("info", {})
            metadata = data.get("metadata", {})
            depth = data.get("marketDeptOrderBook", data.get("marketDepth", {}))
            
            quote = StockQuote(
                symbol=symbol,
                last_price=format_number(price.get("lastPrice")),
                previous_close=format_number(price.get("previousClose")),
                change=format_number(price.get("change")),
                percent_change=format_percentage(price.get("pChange")),
                volume=format_volume(data.get("securityWiseDP", {}).get("quantityTraded"))
                       or format_volume(price.get("totalTradedVolume")),
                open=format_number(price.get("open")),
                high=format_number(price.get("intraDayHighLow", {}).get("max")),
                low=format_number(price.get("intraDayHighLow", {}).get("min")),
                close=format_number(price.get("close") or price.get("lastPrice")),
                vwap=format_number(price.get("vwap")),
                total_traded_value=format_number(price.get("totalTradedValue")),
                total_traded_quantity=format_volume(price.get("totalTradedVolume")),
                year_high=format_number(price.get("weekHighLow", {}).get("max")),
                year_low=format_number(price.get("weekHighLow", {}).get("min")),
                best_5_buy=depth.get("bid") if isinstance(depth, dict) else None,
                best_5_sell=depth.get("ask") if isinstance(depth, dict) else None,
                last_update_time=metadata.get("lastUpdateTime"),
                timestamp=parse_datetime(metadata.get("lastUpdateTime")),
            )
            
            data_cache.set(cache_key, quote, ttl=self.config.CACHE_TTL_REALTIME)
            return quote
        except Exception as exc:
            _debug(f"get_quote parse error: {exc}")
            return None
    
    async def get_multiple_quotes(self, symbols: List[str]) -> List[StockQuote]:
        """Get quotes for multiple stocks concurrently."""
        tasks = [self.get_quote(s) for s in symbols]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return [r for r in results if isinstance(r, StockQuote)]
    
    # ================================================================
    #                     INDEX DATA
    # ================================================================
    
    async def get_all_indices(self) -> List[IndexData]:
        """Get data for all major indices.
        
        NSE endpoint: /api/allIndices
        Returns JSON with key "data" containing list of index objects.
        """
        data = await self._request(
            "/api/allIndices",
            cache_ttl=self.config.CACHE_TTL_INDEX,
        )
        
        if not data or "error" in data:
            return []
        
        indices = []
        try:
            for idx in data.get("data", []):
                indices.append(IndexData(
                    name=idx.get("index", idx.get("indexSymbol", "")),
                    value=format_number(idx.get("last", idx.get("lastPrice"))),
                    change=format_number(idx.get("variation")),
                    percent_change=format_percentage(idx.get("percentChange")),
                    previous_close=format_number(idx.get("previousClose")),
                    open=format_number(idx.get("open")),
                    high=format_number(idx.get("high")),
                    low=format_number(idx.get("low")),
                    timestamp=datetime.now(),
                ))
        except Exception as exc:
            _debug(f"get_all_indices parse error: {exc}")
        
        return indices
    
    async def get_index_data(self, index_name: str) -> Optional[IndexData]:
        """Get real-time data for a specific index by filtering allIndices."""
        all_idx = await self.get_all_indices()
        for idx in all_idx:
            if idx.name and idx.name.upper() == index_name.upper():
                return idx
        # If exact match fails, try partial
        for idx in all_idx:
            if idx.name and index_name.upper() in idx.name.upper():
                return idx
        return None
    
    async def get_market_status(self) -> MarketStatusInfo:
        """Get current market status using local time calculation.
        
        Also tries NSE endpoint /api/marketStatus for live data.
        """
        session = get_market_session()
        open_flag = is_market_open()
        
        status_map = {
            "pre_open": MarketStatus.PRE_OPEN,
            "open": MarketStatus.OPEN,
            "post_close": MarketStatus.POST_CLOSE,
            "closed": MarketStatus.CLOSED,
        }
        
        return MarketStatusInfo(
            market="NSE Equity",
            status=status_map.get(session, MarketStatus.CLOSED),
            trading_time=datetime.now().isoformat() if open_flag else None,
            pre_open_start="09:00:00",
            pre_open_end="09:15:00",
            market_open="09:15:00",
            market_close="15:30:00",
            post_close="15:40:00",
        )
    
    # ================================================================
    #                     DERIVATIVES DATA
    # ================================================================
    
    async def get_option_chain(self, symbol: str) -> Optional[Dict]:
        """Get option chain data using NextApi.
        
        The old /api/option-chain-equities and /api/option-chain-indices endpoints
        now return empty {}. We use NextApi instead and restructure the data.
        """
        data = await self._get_derivatives_data(symbol)
        if not data or "error" in data or not data.get("data"):
            _debug(f"get_option_chain: no derivative data for {symbol}")
            return None
        
        # Restructure into option-chain-like format
        items = data.get("data", [])
        options = [i for i in items if "OPT" in i.get("instrumentType", "")]
        if not options:
            return None
        
        return {
            "records": {
                "data": options,
                "expiryDates": list(set(i.get("expiryDate", "") for i in options)),
                "strikePrices": sorted(set(format_number(str(i.get("strikePrice", "")).strip()) for i in options if i.get("strikePrice"))),
                "timestamp": data.get("timestamp", ""),
            }
        }
    
    async def _get_derivatives_data(self, symbol: str) -> Optional[Dict]:
        """Fetch derivatives data using NSE's NextApi.
        
        NSE has migrated derivative data to a new internal API:
        /api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolDerivativesData&symbol=SYMBOL
        
        The old /api/quote-derivative endpoint returns empty stocks[] arrays.
        """
        return await self._request(
            "/api/NextApi/apiClient/GetQuoteApi",
            params={"functionName": "getSymbolDerivativesData", "symbol": clean_symbol(symbol)},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
    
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
        
        if not data or "error" in data:
            return []
        
        try:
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
                    timestamp=datetime.now(),
                ))
        except Exception as exc:
            _debug(f"get_futures_data parse error: {exc}")
        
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
        
        if not data or "error" in data:
            return []
        
        try:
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
                    timestamp=datetime.now(),
                ))
        except Exception as exc:
            _debug(f"get_options_data parse error: {exc}")
        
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
    
    async def get_historical_data(
        self,
        symbol: str,
        start_date: Optional[Union[str, date]] = None,
        end_date: Optional[Union[str, date]] = None,
        days: Optional[int] = None,
    ) -> List[HistoricalData]:
        """Get historical price data for a stock.
        
        NSE endpoint: /api/historical/cm/equity?symbol=SYM&series=[EQ]&from=DD-MM-YYYY&to=DD-MM-YYYY
        """
        symbol = clean_symbol(symbol)
        
        cache_key = f"historical:{symbol}:{start_date}:{end_date}:{days}"
        cached = historical_cache.get(cache_key)
        if cached:
            return cached
        
        # Build date range
        if days:
            end = date.today()
            start = end - timedelta(days=days)
        else:
            if isinstance(end_date, str):
                end = parse_date(end_date) or date.today()
            else:
                end = end_date or date.today()
            if isinstance(start_date, str):
                start = parse_date(start_date) or (end - timedelta(days=30))
            else:
                start = start_date or (end - timedelta(days=30))
        
        from_str = start.strftime("%d-%m-%Y")
        to_str = end.strftime("%d-%m-%Y")
        
        data = await self._request(
            "/api/historical/cm/equity",
            params={
                "symbol": symbol,
                "series": '["EQ"]',
                "from": from_str,
                "to": to_str,
            },
            cache_ttl=self.config.CACHE_TTL_HISTORICAL,
        )
        
        if not data or "error" in data:
            return []
        
        historical_data: List[HistoricalData] = []
        try:
            for item in data.get("data", []):
                # NSE uses keys like: CH_SYMBOL, CH_TIMESTAMP, CH_OPENING_PRICE, etc.
                # or sometimes: SYMBOL, DATE, OPEN, HIGH, LOW, CLOSE
                hist = HistoricalData(
                    symbol=symbol,
                    date=(
                        parse_date(item.get("CH_TIMESTAMP"))
                        or parse_date(item.get("mTIMESTAMP"))
                        or parse_date(item.get("DATE"))
                        or date.today()
                    ),
                    open=(
                        format_number(item.get("CH_OPENING_PRICE"))
                        or format_number(item.get("OPEN"))
                        or 0.0
                    ),
                    high=(
                        format_number(item.get("CH_TRADE_HIGH_PRICE"))
                        or format_number(item.get("HIGH"))
                        or 0.0
                    ),
                    low=(
                        format_number(item.get("CH_TRADE_LOW_PRICE"))
                        or format_number(item.get("LOW"))
                        or 0.0
                    ),
                    close=(
                        format_number(item.get("CH_CLOSING_PRICE"))
                        or format_number(item.get("CLOSE"))
                        or 0.0
                    ),
                    volume=(
                        format_volume(item.get("CH_TOT_TRADED_QTY"))
                        or format_volume(item.get("VOLUME"))
                        or 0
                    ),
                    vwap=format_number(item.get("VWAP") or item.get("CH_TOT_TRADED_VAL")),
                    total_traded_value=format_number(item.get("CH_TOT_TRADED_VAL")),
                )
                historical_data.append(hist)
            
            if historical_data:
                historical_cache.set(cache_key, historical_data)
        except Exception as exc:
            _debug(f"get_historical_data parse error: {exc}")
        
        return historical_data
    
    async def get_historical_index_data(
        self,
        index_name: str,
        days: Optional[int] = 30,
    ) -> List[HistoricalData]:
        """Get historical index data.
        
        NSE endpoint: /api/historical/indicesHistory?indexType=INDEX&from=DD-MM-YYYY&to=DD-MM-YYYY
        """
        end = date.today()
        start = end - timedelta(days=days or 30)
        
        data = await self._request(
            "/api/historical/indicesHistory",
            params={
                "indexType": index_name,
                "from": start.strftime("%d-%m-%Y"),
                "to": end.strftime("%d-%m-%Y"),
            },
            cache_ttl=self.config.CACHE_TTL_HISTORICAL,
        )
        
        if not data or "error" in data:
            return []
        
        historical_data: List[HistoricalData] = []
        try:
            for item in data.get("data", {}).get("indexCloseOnlineRecords", []):
                historical_data.append(HistoricalData(
                    symbol=index_name,
                    date=parse_date(item.get("EOD_TIMESTAMP")) or date.today(),
                    open=format_number(item.get("EOD_OPEN_INDEX_VAL")) or 0.0,
                    high=format_number(item.get("EOD_HIGH_INDEX_VAL")) or 0.0,
                    low=format_number(item.get("EOD_LOW_INDEX_VAL")) or 0.0,
                    close=format_number(item.get("EOD_CLOSE_INDEX_VAL")) or 0.0,
                    volume=0,
                ))
        except Exception as exc:
            _debug(f"get_historical_index_data parse error: {exc}")
        
        return historical_data
    
    # ================================================================
    #                     COMPANY DATA
    # ================================================================
    
    async def get_company_info(self, symbol: str) -> Optional[CompanyInfo]:
        """Get company information.
        
        NSE endpoint: /api/quote-equity?symbol=SYMBOL
        Company info is embedded in the quote response under 'info' and 'metadata'.
        """
        symbol = clean_symbol(symbol)
        
        data = await self._request(
            "/api/quote-equity",
            params={"symbol": symbol},
            cache_ttl=self.config.CACHE_TTL_FUNDAMENTAL,
        )
        
        if not data or "error" in data:
            return None
        
        try:
            info = data.get("info", {})
            metadata = data.get("metadata", {})
            industry_info = data.get("industryInfo", {})
            
            return CompanyInfo(
                symbol=symbol,
                company_name=info.get("companyName", metadata.get("companyName", "")),
                industry=industry_info.get("industry", info.get("industry", "")),
                sector=industry_info.get("sector", info.get("sector", "")),
                listing_date=metadata.get("listingDate"),
                isin=metadata.get("isin") or info.get("isin"),
                face_value=format_number(metadata.get("faceValue")),
            )
        except Exception as exc:
            _debug(f"get_company_info parse error: {exc}")
            return None
    
    async def get_corporate_actions(
        self,
        symbol: str,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
    ) -> List[CorporateAction]:
        """Get corporate actions for a symbol.
        
        NSE endpoint: /api/corporates-corporateActions?index=equities&symbol=SYMBOL
        """
        symbol = clean_symbol(symbol)
        
        params: Dict[str, Any] = {"index": "equities", "symbol": symbol}
        if from_date:
            params["from_date"] = from_date
        if to_date:
            params["to_date"] = to_date
        
        data = await self._request(
            "/api/corporates-corporateActions",
            params=params,
            cache_ttl=self.config.CACHE_TTL_FUNDAMENTAL,
        )
        
        if not data or "error" in data:
            return []
        
        actions: List[CorporateAction] = []
        try:
            items = data if isinstance(data, list) else data.get("data", data.get("records", []))
            if not isinstance(items, list):
                items = []
            
            for item in items:
                actions.append(CorporateAction(
                    symbol=symbol,
                    company_name=item.get("comp", item.get("companyName", "")),
                    purpose=item.get("subject", item.get("purpose", "")),
                    ex_date=item.get("exdt", item.get("exDate")),
                    record_date=item.get("recdt", item.get("recordDate")),
                    bc_start_date=item.get("bcStrtDt", item.get("bcStartDate")),
                    bc_end_date=item.get("bcEndDt", item.get("bcEndDate")),
                ))
        except Exception as exc:
            _debug(f"get_corporate_actions parse error: {exc}")
        
        return actions
    
    # ================================================================
    #                     MARKET DATA (Gainers / Losers / Active)
    # ================================================================
    
    async def get_gainers_losers(self, index_name: str = "gainers") -> Optional[Dict]:
        """Get raw gainers & losers data.
        
        NSE endpoint: /api/live-analysis-variations?index=gainers
        Returns JSON with keys: NIFTY, BANKNIFTY, FOSec, allSec, etc.
        Each key has a 'data' list of stocks.
        """
        data = await self._request(
            "/api/live-analysis-variations",
            params={"index": index_name},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        if not data or "error" in data or (isinstance(data.get("data"), str)):
            return None
        return data
    
    async def get_top_gainers(self, limit: int = 10) -> List[Dict]:
        """Get top gaining stocks."""
        data = await self.get_gainers_losers()
        if not data:
            return []
        try:
            # Response has keys like NIFTY, BANKNIFTY, allSec etc, each with 'data' list
            # Try NIFTY first, then allSec
            gainers = []
            for key in ("NIFTY", "allSec", "FOSec"):
                sub = data.get(key, {})
                if isinstance(sub, dict) and "data" in sub:
                    gainers = sub["data"]
                    break
            
            if not gainers:
                return []
            
            # Sort by net_price (percent change) descending
            gainers = sorted(
                gainers,
                key=lambda x: float(x.get("net_price", x.get("pChange", 0))),
                reverse=True,
            )
            return [
                {
                    "symbol": g.get("symbol"),
                    "ltp": format_number(g.get("ltp", g.get("lastPrice"))),
                    "change": format_number(g.get("ltp", 0)) - format_number(g.get("prev_price", 0)) if g.get("prev_price") else format_number(g.get("change")),
                    "percent_change": format_percentage(g.get("net_price", g.get("pChange"))),
                    "volume": format_volume(g.get("trade_quantity", g.get("totalTradedVolume"))),
                }
                for g in gainers[:limit]
            ]
        except Exception as exc:
            _debug(f"get_top_gainers parse error: {exc}")
        return []
    
    async def get_top_losers(self, limit: int = 10) -> List[Dict]:
        """Get top losing stocks."""
        data = await self.get_gainers_losers()
        if not data:
            return []
        try:
            losers = []
            for key in ("NIFTY", "allSec", "FOSec"):
                sub = data.get(key, {})
                if isinstance(sub, dict) and "data" in sub:
                    losers = sub["data"]
                    break
            
            if not losers:
                return []
            
            # Sort by net_price ascending (most negative first)
            losers = sorted(
                losers,
                key=lambda x: float(x.get("net_price", x.get("pChange", 0))),
            )
            return [
                {
                    "symbol": l.get("symbol"),
                    "ltp": format_number(l.get("ltp", l.get("lastPrice"))),
                    "change": format_number(l.get("ltp", 0)) - format_number(l.get("prev_price", 0)) if l.get("prev_price") else format_number(l.get("change")),
                    "percent_change": format_percentage(l.get("net_price", l.get("pChange"))),
                    "volume": format_volume(l.get("trade_quantity", l.get("totalTradedVolume"))),
                }
                for l in losers[:limit]
            ]
        except Exception as exc:
            _debug(f"get_top_losers parse error: {exc}")
        return []
    
    async def get_most_active(self, limit: int = 10) -> List[Dict]:
        """Get most active stocks by volume.
        
        NSE endpoint: /api/equity-stockIndices?index=NIFTY%2050
        Falls back to equity-stockIndices data sorted by volume.
        """
        data = await self._request(
            "/api/equity-stockIndices",
            params={"index": "NIFTY 50"},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        
        if not data or "error" in data:
            return []
        
        try:
            items = data.get("data", [])
            if not isinstance(items, list):
                items = []
            # Skip the first item which is the index itself
            stocks = [i for i in items if i.get("symbol") != "NIFTY 50"]
            # Sort by volume descending
            stocks = sorted(
                stocks,
                key=lambda x: float(x.get("totalTradedVolume", 0)),
                reverse=True,
            )
            return [
                {
                    "symbol": a.get("symbol"),
                    "ltp": format_number(a.get("lastPrice")),
                    "volume": format_volume(a.get("totalTradedVolume")),
                    "turnover": format_number(a.get("totalTradedValue")),
                    "percent_change": format_percentage(a.get("pChange")),
                }
                for a in stocks[:limit]
            ]
        except Exception as exc:
            _debug(f"get_most_active parse error: {exc}")
        return []
    
    async def get_advances_declines(self) -> Dict:
        """Get market advances and declines."""
        data = await self._request(
            "/api/market-data-pre-open",
            params={"key": "ALL"},
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        
        if not data or "error" in data:
            return {}
        
        try:
            adv = sum(1 for d in data.get("data", [])
                      if float(d.get("metadata", {}).get("pChange", 0)) > 0)
            dec = sum(1 for d in data.get("data", [])
                      if float(d.get("metadata", {}).get("pChange", 0)) < 0)
            unc = sum(1 for d in data.get("data", [])
                      if float(d.get("metadata", {}).get("pChange", 0)) == 0)
            return {
                "advances": adv,
                "declines": dec,
                "unchanged": unc,
                "total": adv + dec + unc,
            }
        except Exception as exc:
            _debug(f"get_advances_declines parse error: {exc}")
            return {}
    
    # ================================================================
    #                     MUTUAL FUND DATA
    # ================================================================
    
    async def get_mf_nav(self, scheme_code: str) -> Optional[MutualFundData]:
        """Get mutual fund NAV data."""
        data = await self._request(
            "/api/mutual-fund-data",
            params={"scheme": scheme_code},
            cache_ttl=300.0,
        )
        
        if not data or "error" in data:
            return None
        
        try:
            return MutualFundData(
                scheme_name=data.get("schemeName", ""),
                scheme_code=scheme_code,
                nav=format_number(data.get("nav")) or 0.0,
                nav_date=data.get("navDate", ""),
                previous_nav=format_number(data.get("previousNav")),
                change=calculate_change(
                    format_number(data.get("nav", 0)) or 0.0,
                    format_number(data.get("previousNav", 0)) or 0.0,
                ),
                percent_change=format_percentage(data.get("pChange")),
            )
        except Exception as exc:
            _debug(f"get_mf_nav parse error: {exc}")
            return None
    
    async def get_mf_schemes(self, fund_house: Optional[str] = None) -> List[Dict]:
        """Get list of ETF/Mutual fund data available on NSE.
        
        NSE endpoint: /api/etf
        Note: NSE does not expose a full MF scheme list. We use the ETF endpoint instead.
        """
        data = await self._request(
            "/api/etf",
            cache_ttl=3600.0,
        )
        
        if not data or "error" in data:
            return []
        
        try:
            if isinstance(data, list):
                results = data
            else:
                results = data.get("data", data.get("records", []))
            if not isinstance(results, list):
                results = []
            if fund_house:
                fh = fund_house.upper()
                results = [r for r in results if fh in str(r).upper()]
            return results
        except Exception as exc:
            _debug(f"get_mf_schemes parse error: {exc}")
            return []
    
    # ================================================================
    #                     CURRENCY DATA
    # ================================================================
    
    async def get_currency_rate(self, pair: str = "USDINR") -> Optional[CurrencyData]:
        """Get currency exchange rate.
        
        NSE exposes live currency data through the /api/marketStatus endpoint
        under the 'currencyfuture' market entry.
        """
        data = await self._request(
            "/api/marketStatus",
            cache_ttl=self.config.CACHE_TTL_REALTIME,
        )
        
        if not data or "error" in data:
            return None
        
        try:
            # marketStatus has a 'marketState' list with entries for each market
            for state in data.get("marketState", []):
                market = state.get("market", "").lower()
                underlying = state.get("underlying", "")
                
                if "currency" in market and pair.upper() in underlying.upper():
                    last = format_number(state.get("last")) or 0.0
                    return CurrencyData(
                        pair=pair,
                        bid=0.0,
                        ask=0.0,
                        last_price=last,
                        change=0.0,
                        percent_change=0.0,
                        previous_close=0.0,
                        open=0.0,
                        high=0.0,
                        low=0.0,
                        timestamp=datetime.now(),
                    )
            
            _debug(f"get_currency_rate: {pair} not found in marketStatus")
            return None
        except Exception as exc:
            _debug(f"get_currency_rate parse error: {exc}")
            return None
    
    # ================================================================
    #                     SEARCH
    # ================================================================
    
    async def search_symbols(self, query: str) -> List[Dict]:
        """Search for symbols by name.
        
        NSE endpoint: /api/search/autocomplete?q=QUERY
        """
        data = await self._request(
            "/api/search/autocomplete",
            params={"q": query},
            cache_ttl=60.0,
        )
        
        if not data or "error" in data:
            return []
        
        return data.get("symbols", data.get("results", []))
    
    async def get_symbol_info(self, symbol: str) -> Dict:
        """Get comprehensive symbol information (quote + company + history)."""
        symbol = clean_symbol(symbol)
        
        info: Dict[str, Any] = {
            "symbol": symbol,
            "quote": None,
            "company_info": None,
            "historical_data": None,
            "corporate_actions": None,
        }
        
        quote = await self.get_quote(symbol)
        if quote:
            info["quote"] = quote.to_dict()
        
        company_info = await self.get_company_info(symbol)
        if company_info:
            info["company_info"] = company_info.to_dict()
        
        historical = await self.get_historical_data(symbol, days=30)
        if historical:
            info["historical_data"] = [h.to_dict() for h in historical]
        
        actions = await self.get_corporate_actions(symbol)
        if actions:
            info["corporate_actions"] = [a.to_dict() for a in actions]
        
        return info
