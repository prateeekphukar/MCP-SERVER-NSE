# 🇮🇳 NSE India MCP Server

A **Model Context Protocol (MCP)** server providing real-time access to **National Stock Exchange of India** data — equities, derivatives, indices, options chains, and more.

Built for AI assistants and automated trading systems that need live Indian market data.

---

## ✨ Features

| Category | Endpoints | Status |
|----------|-----------|--------|
| **Equity Quotes** | Single & multi-stock real-time quotes | ✅ Live |
| **All Indices** | 135+ NSE indices (NIFTY 50, Bank Nifty, etc.) | ✅ Live |
| **Futures Data** | Stock & Index futures with OI, volume | ✅ Live |
| **Options Data** | Full options chain with Greeks-ready data | ✅ Live |
| **Option Chain** | Complete chain by symbol with strikes & expiries | ✅ Live |
| **Company Info** | Name, sector, ISIN, listing date | ✅ Live |
| **Corporate Actions** | Dividends, splits, bonuses, rights | ✅ Live |
| **Top Gainers** | Sorted by % change | ✅ Live |
| **Top Losers** | Sorted by % change | ✅ Live |
| **Most Active** | By volume (NIFTY 50 constituents) | ✅ Live |
| **Advances/Declines** | Market breadth data | ✅ Live |
| **ETF/MF Schemes** | 312+ ETFs listed on NSE | ✅ Live |
| **Currency Rates** | USDINR from market status | ✅ Live |
| **Symbol Search** | Autocomplete search across NSE | ✅ Live |
| **Market Status** | Open/Closed/Pre-open with timings | ✅ Live |
| **Historical Data** | OHLCV history (when NSE serves it) | ⚠️ Depends on NSE |

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- pip

### Installation

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/mcp-server-nse-minimix.git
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
        # Get real-time quote
        quote = await client.get_quote("RELIANCE")
        print(f"RELIANCE: ₹{quote.last_price} ({quote.percent_change}%)")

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
│       └── tools.py            # MCP tool registrations
├── test_all.py                 # Full test suite (19 datapoints)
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

## 🧪 Test Results

Tested on **24-Feb-2026** during live market hours:

```
============================================================
 NSE MCP Server - Full Datapoint Test
============================================================
  PASS  get_quote('RELIANCE')          ->  StockQuote
  PASS  get_multiple_quotes(...)       ->  list[2]
  PASS  get_all_indices()              ->  list[135]
  PASS  get_index_data('NIFTY 50')     ->  IndexData
  PASS  get_market_status()            ->  MarketStatusInfo
  PASS  get_futures_data('RELIANCE')   ->  list[3]
  PASS  get_options_data('RELIANCE')   ->  list[201]
  PASS  get_nifty_futures()            ->  list[3]
  PASS  get_option_chain('NIFTY')      ->  dict (1143 contracts)
  PASS  get_company_info('RELIANCE')   ->  CompanyInfo
  PASS  get_corporate_actions(...)     ->  list[20]
  PASS  get_top_gainers(3)             ->  list[3]
  PASS  get_top_losers(3)              ->  list[3]
  PASS  get_most_active(3)             ->  list[3]
  PASS  get_advances_declines()        ->  dict
  PASS  get_mf_schemes()               ->  list[312]
  PASS  get_currency_rate('USDINR')    ->  CurrencyData
  PASS  search_symbols('relia')        ->  list[18]

  RESULT:  18 / 19  passed
------------------------------------------------------------
  Only failure: get_historical_data -> NSE returns 503 (their server maintenance)
```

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
| `pandas` | Data manipulation |
| `beautifulsoup4` | HTML parsing |
| `python-dateutil` | Date parsing |
| `pytz` | Timezone handling |

---

## ⚠️ Disclaimer

This project is for **educational and research purposes only**. 

- Not affiliated with NSE India
- Data may have delays; do not use for live trading decisions
- Respect NSE's rate limits and terms of service
- Use responsibly

---

## 📄 License

MIT License

---

## 🤝 Contributing

1. Fork the repo
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request
