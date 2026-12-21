# MCP SERVER NSE

[![CI](https://github.com/prateeekphukar/MCP-SERVER-NSE/actions/workflows/ci.yml/badge.svg)](https://github.com/prateeekphukar/MCP-SERVER-NSE/actions/workflows/ci.yml)

Lets Claude and other AI assistants look up data from the **National Stock Exchange of India**: quotes, history, indices, option chains, futures, movers, deals and corporate actions. It is a [Model Context Protocol](https://modelcontextprotocol.io) (MCP) server, and also works as an async Python client.

[Website](https://prateeekphukar.github.io/MCP-SERVER-NSE/) · [Install](#install) · [Tools](#tools) · [Terms and warnings](TERMS.md) · [Buy me a coffee](https://www.buymeacoffee.com/peedeefff)

> [!WARNING]
> - **NSE's terms prohibit automated data collection.** This server reads NSE's public website, not an official API. Whether and how you use it is your responsibility. Read the [terms and warnings](TERMS.md) first.
> - **This is not investment advice.** Figures can be late or wrong. Don't trade on them.
> - **It has not been tested during market hours yet.**

Ask something like:

- How did the Indian market do today?
- How has RELIANCE done since its last bonus issue?
- Where is the open interest for NIFTY's next expiry?

## Install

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

## Tools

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

## Python client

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

### Client methods

#### Equity Data
| Method | Description |
|--------|-------------|
| `get_quote(symbol)` | Stock quote |
| `get_multiple_quotes([symbols])` | Batch quotes (concurrent) |
| `get_company_info(symbol)` | Company name, sector, ISIN |
| `get_corporate_actions(symbol)` | Dividends, splits, bonuses |

#### Index Data
| Method | Description |
|--------|-------------|
| `get_all_indices()` | All 135+ NSE indices |
| `get_index_data(name)` | One index by its full name |
| `get_index_constituents(name)` | Stocks in an index with prices |
| `get_historical_index_data(name, days)` | Daily index history |

#### Derivatives
| Method | Description |
|--------|-------------|
| `get_futures_data(symbol)` | Futures contracts with OI & volume |
| `get_options_data(symbol)` | Options contracts by symbol |
| `get_option_chain(symbol, expiry)` | Option chain with IV for one expiry, the nearest by default |
| `get_expiry_dates(symbol)` | Option expiry dates, nearest first |
| `get_nifty_futures()` | NIFTY futures shortcut |
| `get_nifty_options()` | NIFTY options shortcut |

#### Market Analysis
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

#### Other
| Method | Description |
|--------|-------------|
| `get_etfs(query)` | ETFs on NSE with price and NAV |
| `get_currency_rate()` | Near-month USDINR futures price |
| `search_symbols(query)` | Symbol search/autocomplete |
| `get_historical_data(symbol, days)` | Daily OHLCV, up to 365 days |

Methods raise `NSEError` when NSE blocks a request, returns nothing usable, or doesn't know the symbol.

## Project structure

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

## Tests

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
| 21 Dec 2026 (after hours) | 25 / 25 | Version 0.3.0 |
| 21 Dec 2026 (after hours) | 13 / 19 | Version 0.1.0. No data for quotes, company info, most active, symbol search and history |
| 24 Feb 2026 (market open) | 18 / 19 | Version 0.1.0. Only history failed (NSE returned 503) |

## How it works

### Session cookies
NSE expects the cookies that its web pages set. The client visits a market data page first, keeps the cookies in memory and refreshes them every 5 minutes.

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

### Compression
Don't add `br` to the `Accept-Encoding` header. NSE would then answer with brotli, which `httpx` can't read without an extra package.

## Dependencies

| Package | Purpose |
|---------|---------|
| `httpx` | Async HTTP client |
| `mcp` (1.x) | MCP server |
| `pytz` | Timezone handling |

## Roadmap

- [ ] Test during market hours
- [ ] BSE data. BSE's API currently refuses automated requests (HTTP 403).
- [ ] Move to version 2 of the `mcp` SDK

## Support

The project is free. If it's useful to you, you can [buy me a coffee](https://www.buymeacoffee.com/peedeefff) or star the repo. Donations support the work on the code and don't buy data or advice.

## Documents

| Document | What it covers |
|---|---|
| [Terms and warnings](TERMS.md) | NSE's terms, investment risk, data accuracy and liability |
| [Privacy](PRIVACY.md) | What leaves your computer, and what doesn't |
| [Security](SECURITY.md) | How to report a problem, and what the server can do |
| [Contributing](CONTRIBUTING.md) | Setup, tests and rules for changes |
| [Changelog](CHANGELOG.md) | What changed in each version |
| [Licence](LICENSE) | MIT, for the code only. It gives no rights to NSE's data |

Not affiliated with NSE, SEBI or Anthropic.
