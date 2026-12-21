import asyncio
import time
from datetime import date, datetime, timedelta

import httpx
import pytest

from conftest import load
from nseindia_mcp.client import QUOTE_API, NSEError
from nseindia_mcp.models import MarketStatus
from nseindia_mcp.utils import format_volume


async def test_quote(client):
    q = await client.get_quote(" reliance ")
    assert (q.symbol, q.last_price, q.previous_close, q.percent_change) == ("RELIANCE", 1235.5, 1246.0, -0.84)
    assert (q.high, q.low, q.volume, q.delivery_percent) == (1247.6, 1229.2, 11049162, 64.66)
    assert q.timestamp == datetime(2026, 12, 21, 16, 0)


async def test_unknown_symbol_is_an_error(client, nse):
    nse.override[QUOTE_API] = load("metadata_unknown")
    with pytest.raises(NSEError, match="Unknown NSE symbol: NOPE"):
        await client.get_quote("NOPE")


async def test_quote_uses_the_series_the_stock_trades_in(client, nse):
    sme = {**load("metadata"), "activeSeries": ["SM"]}
    nse.override[QUOTE_API] = lambda p: sme if p["functionName"] == "getMetaData" else None
    await client.get_quote("SOMESME")
    assert nse.requests[-1][1]["series"] == "SM"


async def test_company_info_does_not_make_later_quotes_stale(client, nse):
    client.config.CACHE_TTL_REALTIME = 0.01
    await client.get_company_info("RELIANCE")
    await asyncio.sleep(0.02)
    before = len(nse.requests)
    await client.get_quote("RELIANCE")
    assert len(nse.requests) == before + 1


async def test_losers_fell_and_gainers_rose(client):
    losers = await client.get_top_losers(3)
    gainers = await client.get_top_gainers(3)
    assert losers[0]["symbol"] == "ADANIENT" and losers[0]["percent_change"] == -5.03
    assert all(m["percent_change"] < 0 for m in losers)
    assert gainers[0] == {
        "symbol": "TITAN", "ltp": 4742.0, "change": 79.4, "percent_change": 1.7, "volume": 1253000,
    }


@pytest.mark.parametrize("raw, expected", [
    ("7,359.08 L", 735908000), ("98.47 K", 98470), ("1.2 Cr", 12000000),
    ("367", 367), (42.9, 42), ("-", None), ("5 X", None), (None, None),
])
def test_format_volume(raw, expected):
    assert format_volume(raw) == expected


async def test_corporate_action_dates(client):
    action = (await client.get_corporate_actions("RELIANCE"))[0]
    assert action.record_date == "05-Jun-2026"
    assert action.bc_start_date is None


async def test_history_is_complete_despite_the_70_row_cap(client, nse):
    def history(params):
        start, end = (datetime.strptime(params[k], "%d-%m-%Y").date() for k in ("from", "to"))
        days = [start + timedelta(d) for d in range((end - start).days + 1)]
        rows = [{"CH_TIMESTAMP": d.isoformat(), "CH_CLOSING_PRICE": 1} for d in days if d.weekday() < 5]
        return {"data": rows[::-1][:70]}

    nse.override["/api/historicalOR/cm/equity"] = history
    rows = await client.get_historical_data("RELIANCE", "2025-12-22", "2026-12-21")
    dates = [r.date for r in rows]
    assert dates == [d for d in (date(2025, 12, 22) + timedelta(i) for i in range(365)) if d.weekday() < 5]


@pytest.mark.parametrize("start, end, message", [
    ("garbage", "", "Invalid date"),
    ("2026-02-01", "2026-01-01", "after end date"),
    ("2020-01-01", "2026-01-01", "At most 365 days"),
])
async def test_bad_history_ranges(client, start, end, message):
    with pytest.raises(NSEError, match=message):
        await client.get_historical_data("RELIANCE", start, end)


async def test_market_status_comes_from_nse_not_the_clock(client, nse):
    assert (await client.get_market_status()).status == MarketStatus.CLOSED
    status = load("market_status")
    status["marketState"][0]["marketStatus"] = "Open"
    nse.override["/api/marketStatus"] = status
    client.config.CACHE_TTL_REALTIME = 0
    from nseindia_mcp.cache import api_cache
    api_cache.clear()
    assert (await client.get_market_status()).status == MarketStatus.OPEN


async def test_currency_does_not_invent_values(client):
    rate = await client.get_currency_rate("usdinr")
    assert (rate.last_price, rate.expiry_date, rate.bid) == (92.5325, "29-Dec-2026", None)
    with pytest.raises(NSEError, match="Only USDINR"):
        await client.get_currency_rate("EURINR")


async def test_index_lookup_needs_the_exact_name(client):
    assert (await client.get_index_data("nifty 50")).advances == 12
    with pytest.raises(NSEError, match="Did you mean: NIFTY BANK"):
        await client.get_index_data("BANK")


async def test_constituents_leave_out_the_index_itself(client):
    assert [s["symbol"] for s in await client.get_index_constituents("NIFTY 50")][0] == "ADANIENT"


async def test_option_chain(client, nse):
    chain = await client.get_option_chain("nifty")
    assert chain["expiry"] == "22-Dec-2026"  # the nearest, although NSE's list is not in order
    assert nse.requests[-1][1]["type"] == "Indices"
    strike = next(s for s in chain["strikes"] if s["strike_price"] == 25550)
    assert (strike["ce"]["ltp"], strike["ce"]["iv"], strike["pe"]["oi"]) == (85.45, 14.31, 109248)


async def test_option_chain_leaves_out_contracts_that_do_not_exist(client, nse):
    data = load("option_chain")
    data["records"]["data"][0]["CE"] = {"strikePrice": 0, "openInterest": 0, "lastPrice": 0}
    nse.override["/api/option-chain-v3"] = data
    strike = (await client.get_option_chain("NIFTY"))["strikes"][0]
    assert "ce" not in strike and "pe" in strike


async def test_unknown_expiry_lists_the_valid_ones(client):
    with pytest.raises(NSEError, match="Use one of: 22-Dec-2026"):
        await client.get_option_chain("NIFTY", "01-Jan-2020")


async def test_no_derivatives_is_an_error(client, nse):
    nse.override[QUOTE_API] = {"data": [], "timestamp": None}
    nse.override["/api/option-chain-contract-info"] = {}
    with pytest.raises(NSEError, match="No futures or options"):
        await client.get_futures_data("NOPE")
    with pytest.raises(NSEError, match="No options are listed"):
        await client.get_expiry_dates("NOPE")


async def test_futures_carry_nse_time(client):
    futures = await client.get_futures_data("RELIANCE")
    assert [f.expiry_date for f in futures] == ["29-Dec-2026", "25-Jan-2027", "23-Feb-2027"]
    assert futures[0].timestamp == datetime(2026, 12, 21, 15, 45)


async def test_blocked_requests_retry_once_then_fail(client, nse):
    nse.override["/api/allIndices"] = httpx.Response(403)
    with pytest.raises(NSEError, match="HTTP 403"):
        await client.get_all_indices()
    assert [r if r == "cookies" else r[0] for r in nse.requests] == [
        "cookies", "/api/allIndices", "cookies", "/api/allIndices",
    ]


async def test_concurrent_calls_share_one_cookie_refresh(client, nse):
    await client.get_multiple_quotes(["RELIANCE", "TCS", "INFY"])
    assert nse.requests.count("cookies") == 1


async def test_rate_limit_is_enforced(client):
    client.config.RATE_LIMIT_REQUESTS = 2
    client.config.RATE_LIMIT_WINDOW = 0.3
    started = time.monotonic()
    await client.get_all_indices()
    await client.get_market_status()
    assert time.monotonic() - started < 0.25
    await client.search_symbols("relia")
    assert time.monotonic() - started >= 0.29


@pytest.mark.parametrize("failure", [httpx.Response(503), httpx.ReadTimeout("slow")])
async def test_a_passing_failure_is_retried(client, nse, failure):
    client.config.RETRY_DELAY = 0
    failures = [failure]

    def answer(params):
        if not failures:
            return None
        problem = failures.pop()
        if isinstance(problem, Exception):
            raise problem
        return problem

    nse.override["/api/allIndices"] = answer
    assert (await client.get_index_data("NIFTY 50")).value == 25562.55


async def test_a_lasting_failure_is_reported(client, nse):
    client.config.RETRY_DELAY = 0
    nse.override["/api/allIndices"] = httpx.Response(503)
    with pytest.raises(NSEError, match="HTTP 503"):
        await client.get_all_indices()
    assert len([r for r in nse.requests if r != "cookies"]) == 2


async def test_session_cookies_are_sent(client, nse):
    await client.get_all_indices()
    assert nse.cookies == ["nsit=1"]
