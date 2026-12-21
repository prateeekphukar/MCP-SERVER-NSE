"""Show top 3 stocks' options data from NSE — writes to file."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), 'src')))
from nseindia_mcp.client import NSEClient, NSEError
from nseindia_mcp.utils import parse_date

OUT = os.path.join(os.path.dirname(__file__), "options_out.txt")

async def main():
    lines = []
    def p(msg=""):
        lines.append(msg)
        print(msg)

    async with NSEClient() as client:
        # Not every active stock has options, so start from the F&O gainers
        active = await client.get_top_gainers(3, "F&O")
        symbols = [s["symbol"] for s in active]
        p(f"Top 3 F&O Gainers: {', '.join(symbols)}")
        p()

        for sym in symbols:
            p("=" * 70)
            q = await client.get_quote(sym)
            if q:
                p(f"  {sym}  |  LTP: {q.last_price}  |  Change: {q.change} ({q.percent_change}%)")
            p("-" * 70)

            try:
                opts = await client.get_options_data(sym)
            except NSEError:
                p("  No options data available.")
                p()
                continue

            expiries = sorted(set(o.expiry_date for o in opts), key=parse_date)
            nearest = expiries[0] if expiries else None

            near_opts = [o for o in opts if o.expiry_date == nearest]
            near_opts.sort(key=lambda x: x.volume or 0, reverse=True)

            p(f"  Nearest Expiry: {nearest}  |  Total Contracts: {len(near_opts)}")
            p()
            p(f"  {'Type':<4} {'Strike':>10} {'LTP':>10} {'Change':>10} {'Volume':>12} {'OI':>12} {'OI Chg':>12}")
            p(f"  {'----':<4} {'------':>10} {'---':>10} {'------':>10} {'------':>12} {'--':>12} {'------':>12}")

            for o in near_opts[:10]:
                try:
                    p(f"  {o.option_type:<4} {o.strike_price:>10.2f} {o.last_price:>10.2f} {o.change:>10.2f} {o.volume:>12,} {o.oi:>12,} {o.oi_change:>12,}")
                except (TypeError, ValueError):  # a value NSE did not send
                    p(f"  {o.option_type:<4} {str(o.strike_price):>10} {str(o.last_price):>10} {str(o.change):>10} {str(o.volume):>12} {str(o.oi):>12} {str(o.oi_change):>12}")
            p()

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

if __name__ == "__main__":
    asyncio.run(main())
