# 🇮🇳 NSE India data client (MCP server in progress)

An async Python client for **National Stock Exchange of India** data: indices, futures, options chains, corporate actions, gainers and losers, and more.

> [!NOTE]
> **Status:** the Python client works today. The **Model Context Protocol (MCP)** tools are defined in `tools.py`, but there is no server entry point yet, so you can't add this to an AI assistant as an MCP server. See [Roadmap](#-roadmap).

---

## ✨ Features

Status is from the last full test run on **21 December 2026**, after market hours.

| Category | What you get | Status |
|----------|-----------|--------|
| **All Indices** | 135+ NSE indices (NIFTY 50, Bank Nifty, etc.) | ✅ Working |
| **Futures Data** | Stock and index futures with OI and volume | ✅ Working |
| **Options Data** | Options contracts by symbol | ✅ Working |
| **Option Chain** | Complete chain by symbol with strikes and expiries | ✅ Working |
| **Corporate Actions** | Dividends, splits, bonuses, rights | ✅ Working |
| **Top Gainers / Losers** | Sorted by % change | ✅ Working |
| **Advances/Declines** | Market breadth data | ✅ Working |
| **ETF Schemes** | ETFs listed on NSE | ✅ Working |
| **Currency Rates** | USDINR from market status | ✅ Working |
| **Market Status** | Open/Closed/Pre-open with timings | ✅ Working |
| **Equity Quotes** | Single and multi-stock quotes | ⚠️ Returned no data |
| **Company Info** | Name, sector, ISIN, listing date | ⚠️ Returned no data |
| **Most Active** | By volume (NIFTY 50 constituents) | ⚠️ Returned no data |
| **Symbol Search** | Autocomplete search across NSE | ⚠️ Returned no data |
| **Historical Data** | OHLCV history | ⚠️ Returned no data |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.11+
- pip

### Installation

```bash
# Clone the repo
git clone https://github.com/prateeekphukar/mcp-server-nse-minimix.git
cd mcp-server-nse-minimix

# Install dependencies
pip install -e .
```

### Usage

```python
import asyncio
from nseindia_mcp.client import NSEClient

async def main():
    async with NSEClient() as client:
        # Get all 135+ indices
        indices = await client.get_all_indices()
        for idx in indices[:5]:
            print(f"{idx.name}: {idx.value}")

        # Get NIFTY futures
        futures = await client.get_nifty_futures()
        for f in futures:
            print(f"NIFTY {f.expiry_date}: ₹{f.last_price} OI={f.oi:,}")

        # Get options chain
        chain = await client.get_option_chain("NIFTY")
        print(f"NIFTY options: {len(chain['records']['data'])} contracts")

        # Top gainers
        gainers = await client.get_top_gainers(5)
        for g in gainers:
            print(f"  {g['symbol']}: {g['percent_change']}%")

asyncio.run(main())
```

---

## 📦 Project Structure

```
mcp-server-nse-minimix/
├── pyproject.toml              # Project metadata & dependencies
├── README.md
├── src/
│   └── nseindia_mcp/
│       ├── __init__.py         # Package init
│       ├── client.py           # Core NSEClient with all API methods
│       ├── config.py           # Server configuration & endpoints
│       ├── models.py           # Data models (StockQuote, IndexData, etc.)
│       ├── cache.py            # TTL-based caching layer
│       ├── utils.py            # Formatting & helper utilities
│       └── tools.py            # MCP tool definitions (not wired to a server yet)
├── test_all.py                 # Live check of 19 datapoints
└── show_options.py             # Example: display top 3 stock options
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
| `get_index_data(name)` | Specific index by name |

### Derivatives
| Method | Description |
|--------|-------------|
| `get_futures_data(symbol)` | Futures contracts with OI & volume |
| `get_options_data(symbol)` | Options contracts by symbol |
| `get_option_chain(symbol)` | Full option chain |
| `get_nifty_futures()` | NIFTY futures shortcut |
| `get_nifty_options()` | NIFTY options shortcut |

### Market Analysis
| Method | Description |
|--------|-------------|
| `get_top_gainers(limit)` | Top gaining stocks |
| `get_top_losers(limit)` | Top losing stocks |
| `get_most_active(limit)` | Most active by volume |
| `get_advances_declines()` | Market breadth |
| `get_market_status()` | Market open/closed status |

### Other
| Method | Description |
|--------|-------------|
| `get_mf_schemes()` | ETF/MF schemes on NSE |
| `get_currency_rate(pair)` | USDINR exchange rate |
| `search_symbols(query)` | Symbol search/autocomplete |
| `get_historical_data(symbol, days)` | Historical OHLCV |

---

## 🧪 Tests

`test_all.py` calls the live NSE site, so results change when NSE changes its API.

```bash
python test_all.py
```

| Date | Passed | Notes |
|---|---|---|
| 21 Dec 2026 (after hours) | 13 / 19 | No data for quotes, company info, most active, symbol search and history |
| 24 Feb 2026 (market open) | 18 / 19 | Only history failed (NSE returned 503) |

---

## 🔑 How It Works

### Cookie Management
NSE India uses **Akamai Bot Manager** to protect its APIs. This server handles it by:
1. Visiting `/market-data/live-equity-market` to obtain the critical `nsit` session cookie
2. Accumulating cookies across requests for session persistence
3. Auto-refreshing cookies every 5 minutes

### NSE NextApi
NSE recently migrated derivative data to a new internal API:
```
/api/NextApi/apiClient/GetQuoteApi?functionName=getSymbolDerivativesData&symbol=SYMBOL
```
The old `/api/quote-derivative` endpoint returns empty data. This server uses the new NextApi for all derivatives.

### No `Accept-Encoding` Header
NSE returns **brotli-compressed** responses when `Accept-Encoding: br` is sent. Since `httpx` (HTTP/1.1 mode) cannot auto-decompress brotli, we intentionally omit this header so NSE sends plain JSON.

---

## 📋 Dependencies

| Package | Purpose |
|---------|---------|
| `httpx` | Async HTTP client |
| `mcp` (1.x) | MCP tool definitions |
| `pandas` | Data manipulation |
| `beautifulsoup4`, `lxml` | HTML parsing |
| `python-dateutil` | Date parsing |
| `pytz` | Timezone handling |

---

## 🗺️ Roadmap

- [ ] Fix the endpoints that return no data
- [ ] Add an MCP server entry point that registers the tools in `tools.py`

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
5. Open a Pull Request
