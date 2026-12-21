"""Check every data source against the live NSE site.

Unlike tests/, this needs a network connection. It checks that values make
sense, because a wrong answer from a changed API is worse than an error.
"""
import asyncio
import sys

from nseindia_mcp.client import NSEClient

CHECKS = [
    ("get_quote", lambda c: c.get_quote("RELIANCE"), lambda q: q.low <= q.last_price <= q.high),
    ("get_multiple_quotes", lambda c: c.get_multiple_quotes(["TCS", "M&M"]), lambda q: [x.symbol for x in q] == ["TCS", "M&M"]),
    ("get_company_info", lambda c: c.get_company_info("RELIANCE"), lambda i: i.isin == "INE002A01018"),
    ("get_corporate_actions", lambda c: c.get_corporate_actions("RELIANCE"), lambda a: any(x.record_date for x in a)),
    ("get_historical_data", lambda c: c.get_historical_data("RELIANCE", days=365), lambda h: len(h) > 230 and h[0].date < h[-1].date),
    ("get_historical_index_data", lambda c: c.get_historical_index_data("NIFTY 50", days=365), lambda h: len(h) > 230),
    ("search_symbols", lambda c: c.search_symbols("relia"), lambda r: any(x["symbol"] == "RELIANCE" for x in r)),
    ("get_all_indices", lambda c: c.get_all_indices(), lambda i: len(i) > 100),
    ("get_index_data", lambda c: c.get_index_data("NIFTY 50"), lambda i: i.value > 0 and i.pe_ratio),
    ("get_index_constituents", lambda c: c.get_index_constituents("NIFTY 50"), lambda s: len(s) == 50),
    ("get_market_status", lambda c: c.get_market_status(), lambda s: s.status.value != "no_data"),
    ("get_futures_data", lambda c: c.get_futures_data("RELIANCE"), lambda f: len(f) == 3),
    ("get_options_data", lambda c: c.get_options_data("RELIANCE"), lambda o: {x.option_type for x in o} == {"CE", "PE"}),
    ("get_option_chain", lambda c: c.get_option_chain("NIFTY"), lambda o: any(s.get("ce", {}).get("iv") for s in o["strikes"])),
    ("get_top_gainers", lambda c: c.get_top_gainers(3, "ALL"), lambda g: g and all(x["percent_change"] > 0 and x["volume"] for x in g)),
    ("get_top_losers", lambda c: c.get_top_losers(3, "ALL"), lambda g: g and all(x["percent_change"] < 0 for x in g)),
    ("get_most_active", lambda c: c.get_most_active(3), lambda a: a[0]["volume"] >= a[1]["volume"]),
    ("get_advances_declines", lambda c: c.get_advances_declines(), lambda b: b["total"] == b["advances"] + b["declines"] + b["unchanged"]),
    ("get_52week_high_low", lambda c: c.get_52week_high_low("low"), lambda s: isinstance(s, list)),
    ("get_large_deals", lambda c: c.get_large_deals("bulk"), lambda d: d["as_on_date"]),
    ("get_pre_open_data", lambda c: c.get_pre_open_data(), lambda p: len(p) == 50),
    ("get_fii_dii_activity", lambda c: c.get_fii_dii_activity(), lambda f: len(f) == 2),
    ("get_trading_holidays", lambda c: c.get_trading_holidays(), lambda h: len(h) > 5),
    ("get_etfs", lambda c: c.get_etfs("gold"), lambda e: any(x["symbol"] == "GOLDBEES" for x in e)),
    ("get_currency_rate", lambda c: c.get_currency_rate(), lambda r: r.last_price > 0 and r.expiry_date),
]


async def main() -> int:
    failed = 0
    async with NSEClient() as client:
        for name, call, is_valid in CHECKS:
            try:
                problem = None if is_valid(await call(client)) else "unexpected data"
            except Exception as exc:
                problem = f"{type(exc).__name__}: {exc}"
            failed += problem is not None
            print(f"  {'FAIL' if problem else 'PASS'}  {name}" + (f"  ->  {problem}" if problem else ""))
    print(f"\n  {len(CHECKS) - failed} / {len(CHECKS)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
