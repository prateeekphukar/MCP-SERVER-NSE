# 🇮🇳 MCP SERVER NSE

[![CI](https://github.com/prateeekphukar/MCP-SERVER-NSE/actions/workflows/ci.yml/badge.svg)](https://github.com/prateeekphukar/MCP-SERVER-NSE/actions/workflows/ci.yml)

A **Model Context Protocol (MCP)** server and async Python client for **National Stock Exchange of India** data: quotes, history, indices, option chains and analytics, futures, movers, deals and corporate actions.

**Website:** https://prateeekphukar.github.io/MCP-SERVER-NSE/

---

## ✨ Tools

The server has 33 tools and 4 resources. All of them returned valid data from the live site on **21 December 2026**, after market hours.

| Category | Tools |
|----------|-------|
| **Stocks** | `get_stock_quote`, `get_multiple_quotes`, `search_stock`, `get_company_info`, `get_corporate_actions`, `get_historical_data` |
| **Options** | `get_option_chain`, `get_option_chain_analysis`, `get_pcr`, `get_max_pain`, `get_oi_analysis`, `get_iv_data`, `get_options_for_strike`, `get_expiry_dates` |
| **Futures** | `get_futures` |
| **Market** | `get_market_status`, `get_market_overview`, `get_market_breadth`, `get_sector_performance`, `get_india_vix`, `get_fii_dii_activity`, `get_trading_holidays` |
| **Indices** | `get_index_data`, `get_index_constituents`, `get_index_history` |
| **Movers and deals** | `get_top_gainers_losers`, `get_most_active_securities`, `get_52week_high_low`, `get_bulk_deals`, `get_block_deals`, `get_pre_open_data` |
| **Other** | `get_etfs`, `get_usdinr_futures_price` |

Resources: `market://status`, `market://nifty50`, `market://banknifty`, `market://indices`

If NSE blocks a request or changes an API, the tool returns an error that says so, not an empty result.

---

## 🚀 Quick Start

### Claude Code plugin

This installs the server and its skills together. You need [uv](https://docs.astral.sh/uv/getting-started/installation/), which fetches Python and the dependencies for you.

```
/plugin install nse-india --marketplace prateeekphukar/MCP-SERVER-NSE
```

Then ask a question, or call a skill directly:

| Skill | What it does |
|-------|--------------|
| `/nse-india:market-wrap` | NIFTY, sectors, breadth, movers, VIX and FII/DII flows for the day |
| `/nse-india:stock-snapshot RELIANCE` | Price, trend, delivery, 52-week range and corporate actions for one stock |
| `/nse-india:option-chain NIFTY` | PCR, max pain, OI levels and IV for an expiry |

The first start downloads the dependencies. If Claude Code reports that the server timed out, open `/mcp` and reconnect.

### Other MCP clients

You need Python 3.11+.

```bash
git clone https://github.com/prateeekphukar/MCP-SERVER-NSE.git
cd MCP-SERVER-NSE
pip install -e .
```

This adds a `nseindia-mcp` command that runs the server over stdio.

**Claude Desktop, Cursor and others**

```json
{
  "mcpServers": {
    "nse-india": {
      "command": "nseindia-mcp"
    }
  }
}
```

If the command isn't found, use its full path (`where nseindia-mcp` on Windows, `which nseindia-mcp` elsewhere).

### Use the Python client directly

```python
import asyncio
from nseindia_mcp.client import NSEClient, NSEError

async def main():
    async with NSEClient() as client:
        quote = await client.get_quote("RELIANCE")
        print(f"{quote.symbol}: ₹{quote.last_price} ({quote.percent_change}%)")

        for f in await client.get_nifty_futures():
            print(f"NIFTY {f.expiry_date}: ₹{f.last_price} OI={f.oi:,}")

        chain = await client.get_option_chain("NIFTY")
        print(f"{chain['expiry']}: {len(chain['strikes'])} strikes")

        try:
            await client.get_quote("NOTASYMBOL")
        except NSEError as exc:
            print(exc)

asyncio.run(main())
```

---

## 📦 Project Structure

```
MCP-SERVER-NSE/
├── .claude-plugin/             # Claude Code plugin and marketplace manifests
├── skills/                     # Skills that use the server's tools
├── pyproject.toml              # Project metadata & dependencies
├── README.md
├── src/
│   └── nseindia_mcp/
│       ├── __init__.py         # Package init
│       ├── server.py           # MCP server entry point
│       ├── tools.py            # MCP tools and resources
│       ├── client.py           # NSEClient with all API methods
│       ├── analysis.py         # PCR, max pain, OI levels, ATM IV
│       ├── config.py           # Settings
│       ├── models.py           # Data models (StockQuote, IndexData, etc.)
│       ├── cache.py            # TTL-based caching layer
│       └── utils.py            # Formatting and parsing helpers
├── docs/                       # The website, served by GitHub Pages
├── tests/                      # Offline tests using recorded NSE responses
├── live_check.py               # Checks every data source against the live site
└── show_options.py             # Example: options of the top 3 F&O gainers
```

---

## 🔧 API Reference

### Equity Data
| Method | Description |
|--------|-------------|
| `get_quote(symbol)` | Real-time stock quote |
| `get_multiple_quotes([symbols])` | Batch quotes (concurrent) |
| `get_company_info(symbol)` | Company name, sector, ISIN |
| `get_corporate_actions(symbol)` | Dividends, splits, bonuses |

### Index Data
| Method | Description |
|--------|-------------|
| `get_all_indices()` | All 135+ NSE indices |
| `get_index_data(name)` | One index by its full name |
| `get_index_constituents(name)` | Stocks in an index with prices |
| `get_historical_index_data(name, days)` | Daily index history |

### Derivatives
| Method | Description |
|--------|-------------|
| `get_futures_data(symbol)` | Futures contracts with OI & volume |
| `get_options_data(symbol)` | Options contracts by symbol |
| `get_option_chain(symbol, expiry)` | Option chain with IV for one expiry, the nearest by default |
| `get_expiry_dates(symbol)` | Option expiry dates, nearest first |
| `get_nifty_futures()` | NIFTY futures shortcut |
| `get_nifty_options()` | NIFTY options shortcut |

### Market Analysis
| Method | Description |
|--------|-------------|
| `get_top_gainers(limit, index)` | Top gaining stocks |
| `get_top_losers(limit, index)` | Top losing stocks |
| `get_most_active(limit, by)` | Most active by volume or value |
| `get_52week_high_low(kind)` | New 52-week highs or lows |
| `get_large_deals(kind, symbol)` | Bulk or block deals |
| `get_pre_open_data(limit)` | Pre-open session results |
| `get_fii_dii_activity()` | FII and DII buying and selling |
| `get_advances_declines()` | Market breadth |
| `get_market_status()` | Market status as reported by NSE |
| `get_trading_holidays()` | Equity market holidays |

### Other
| Method | Description |
|--------|-------------|
| `get_etfs(query)` | ETFs on NSE with price and NAV |
| `get_currency_rate()` | Near-month USDINR futures price |
| `search_symbols(query)` | Symbol search/autocomplete |
| `get_historical_data(symbol, days)` | Daily OHLCV, up to 365 days |

Methods raise `NSEError` when NSE blocks a request, returns nothing usable, or doesn't know the symbol.

---

## 🧪 Tests

The tests run offline against recorded NSE responses:

```bash
pip install -e ".[dev]"
pytest
```

`live_check.py` calls the live NSE site and checks that the values make sense. Run it when a tool starts failing, to see what NSE changed:

```bash
python live_check.py
```

| Date | Passed | Notes |
|---|---|---|
| 21 Dec 2026 (after hours) | 25 / 25 | Version 0.2.0 |
| 21 Dec 2026 (after hours) | 13 / 19 | Version 0.1.0. No data for quotes, company info, most active, symbol search and history |
| 24 Feb 2026 (market open) | 18 / 19 | Version 0.1.0. Only history failed (NSE returned 503) |

---

## 🔑 How It Works

### Cookie Management
NSE India uses **Akamai Bot Manager** to protect its APIs. This server handles it by:
1. Visiting `/market-data/live-equity-market` to obtain the critical `nsit` session cookie
2. Accumulating cookies across requests for session persistence
3. Auto-refreshing cookies every 5 minutes

### NSE NextApi
NSE has moved quotes and derivatives to a new internal API:
```
/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolDerivativesData&symbol=SYMBOL
```
The old `/api/quote-equity` and `/api/quote-derivative` endpoints no longer return data.

### History limit
NSE returns at most 70 rows of history per request without saying so. The client fetches longer ranges in 90-day windows.

Prices are not adjusted for splits or bonuses.

### Failures
A timeout, HTTP 429 or server error is retried once. After that the tool returns an error, never an empty or invented result. Set `NSE_REQUEST_TIMEOUT` (default 10 seconds) to change how long a request may take.

### Rate limit
The client sends at most 50 requests a minute and waits when it reaches that. Set `NSE_RATE_LIMIT` to change it.

### No `Accept-Encoding` Header
NSE returns **brotli-compressed** responses when `Accept-Encoding: br` is sent. Since `httpx` (HTTP/1.1 mode) cannot auto-decompress brotli, we intentionally omit this header so NSE sends plain JSON.

---

## 📋 Dependencies

| Package | Purpose |
|---------|---------|
| `httpx` | Async HTTP client |
| `mcp` (1.x) | MCP server |
| `pytz` | Timezone handling |

---

## 🗺️ Roadmap

- [ ] BSE data. BSE's API currently refuses automated requests (HTTP 403).
- [ ] Move to version 2 of the `mcp` SDK

---

## ⚠️ Disclaimer

This project is for **educational and research purposes only**. 

- Not affiliated with NSE India
- Data may have delays; do not use for live trading decisions
- Respect NSE's rate limits and terms of service
- Use responsibly

---

## 📄 License

[MIT](LICENSE)

---

## 🤝 Contributing

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request. CI runs `pytest` and `ruff check .`
