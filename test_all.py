"""Test all NSE MCP Server datapoints — output to file."""
import asyncio
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'src')))

from nseindia_mcp.client import NSEClient, _debug

# Redirect debug to a log file
LOG_PATH = os.path.join(os.path.dirname(__file__), "debug_log.txt")
RESULT_PATH = os.path.join(os.path.dirname(__file__), "test_results.txt")

debug_file = open(LOG_PATH, "w", encoding="utf-8")
result_file = open(RESULT_PATH, "w", encoding="utf-8")

import nseindia_mcp.client as client_mod
# Monkey-patch debug to write to file
orig_debug = client_mod._debug
def file_debug(msg):
    debug_file.write(msg + "\n")
    debug_file.flush()
client_mod._debug = file_debug


def out(msg):
    result_file.write(msg + "\n")
    result_file.flush()
    print(msg)


async def test_all():
    out("=" * 60)
    out(" NSE MCP Server - Full Datapoint Test")
    out("=" * 60)

    async with NSEClient() as client:
        tests = [
            ("get_quote('RELIANCE')", lambda: client.get_quote("RELIANCE")),
            ("get_multiple_quotes(['TCS','INFY'])", lambda: client.get_multiple_quotes(["TCS", "INFY"])),
            ("get_all_indices()", lambda: client.get_all_indices()),
            ("get_index_data('NIFTY 50')", lambda: client.get_index_data("NIFTY 50")),
            ("get_market_status()", lambda: client.get_market_status()),
            ("get_futures_data('RELIANCE')", lambda: client.get_futures_data("RELIANCE")),
            ("get_options_data('RELIANCE')", lambda: client.get_options_data("RELIANCE")),
            ("get_nifty_futures()", lambda: client.get_nifty_futures()),
            ("get_option_chain('NIFTY')", lambda: client.get_option_chain("NIFTY")),
            ("get_historical_data('RELIANCE', days=7)", lambda: client.get_historical_data("RELIANCE", days=7)),
            ("get_company_info('RELIANCE')", lambda: client.get_company_info("RELIANCE")),
            ("get_corporate_actions('RELIANCE')", lambda: client.get_corporate_actions("RELIANCE")),
            ("get_top_gainers(3)", lambda: client.get_top_gainers(3)),
            ("get_top_losers(3)", lambda: client.get_top_losers(3)),
            ("get_most_active(3)", lambda: client.get_most_active(3)),
            ("get_advances_declines()", lambda: client.get_advances_declines()),
            ("get_mf_schemes()", lambda: client.get_mf_schemes()),
            ("get_currency_rate('USDINR')", lambda: client.get_currency_rate("USDINR")),
            ("search_symbols('relia')", lambda: client.search_symbols("relia")),
        ]

        passed = 0
        failed_list = []

        for name, func in tests:
            try:
                res = await func()
                if res is None:
                    failed_list.append(f"{name} -> returned None")
                elif isinstance(res, list) and len(res) == 0:
                    failed_list.append(f"{name} -> returned empty list")
                elif isinstance(res, dict) and not res:
                    failed_list.append(f"{name} -> returned empty dict")
                else:
                    passed += 1
                    if isinstance(res, list):
                        out(f"  PASS  {name}  ->  list[{len(res)}]")
                    elif isinstance(res, dict):
                        keys = list(res.keys())[:5]
                        out(f"  PASS  {name}  ->  dict keys={keys}")
                    else:
                        out(f"  PASS  {name}  ->  {type(res).__name__}")
            except Exception as exc:
                failed_list.append(f"{name} -> EXCEPTION: {exc}")

        out("")
        out("-" * 60)
        out(f"  RESULT:  {passed} / {len(tests)}  passed")
        out("-" * 60)
        if failed_list:
            out("")
            out("  FAILED tests:")
            for f in failed_list:
                out(f"    X  {f}")
        else:
            out("  All tests returned valid non-empty data!")
        out("")

    debug_file.close()
    result_file.close()


if __name__ == "__main__":
    asyncio.run(test_all())
