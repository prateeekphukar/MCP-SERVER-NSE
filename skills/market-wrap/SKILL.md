---
name: market-wrap
description: Summarise the Indian stock market for the day using live NSE data - NIFTY and Bank NIFTY, sectors, breadth, top movers, India VIX and FII/DII flows. Use when the user asks how the Indian market, NSE or NIFTY did today, or wants a market wrap, closing summary or morning brief.
---

# Market wrap

Use the tools of the `nse` MCP server. They don't depend on each other, so call them together:

- `get_market_status`: is the market open, and which day is the data for?
- `get_index_data` for `NIFTY 50` and for `NIFTY BANK`
- `get_sector_performance`
- `get_market_breadth`
- `get_top_gainers_losers`
- `get_india_vix`
- `get_fii_dii_activity`

Add `get_most_active_securities`, `get_52week_high_low`, `get_bulk_deals` or `get_block_deals` only if the user wants more depth.

## Reading the data

- Date everything from the timestamps in the results, not from today's date. On a holiday or before the open, the figures are from the last session.
- If the market is open, say the figures are intraday and give the time.
- FII/DII and deal figures carry their own date. They are published in the evening, so during the day they describe the previous session. Say which session they cover. FII/DII values are in crore rupees.
- Breadth covers every traded security, including bonds and SME stocks. Call them "securities", not "stocks".
- Report what moved, not why. These tools carry no news. If the user asks for reasons, look for a news source and cite it, or say the cause is unknown.

## Answer

Lead with one sentence on the day: NIFTY's level, its points and percent change, and the overall tone. Then cover, briefly: Bank NIFTY, best and worst sectors, breadth, top three gainers and losers, VIX, and flows. Finish with the data timestamp.

If a tool fails, leave that part out and say so. Don't fill the gap from memory.
