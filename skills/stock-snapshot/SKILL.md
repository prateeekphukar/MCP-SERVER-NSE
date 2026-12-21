---
name: stock-snapshot
description: Look up one NSE-listed Indian stock and summarise its price, recent trend, volume, delivery percentage, 52-week range and corporate actions from live NSE data. Use when the user asks about a specific Indian share such as RELIANCE or TCS, or wants to compare a few of them.
argument-hint: "[symbol or company name]"
---

# Stock snapshot

Use the tools of the `nse` MCP server.

1. **Find the symbol.** If the user gave a company name, or you aren't sure of the symbol, call `search_stock`. If several companies fit, ask which one. Don't guess.
2. **Fetch together:** `get_stock_quote`, `get_company_info`, `get_corporate_actions`, and `get_historical_data` with `days` set to 90. Ask for more history only if the question needs it, since a year is about 250 rows. To compare stocks, use `get_multiple_quotes`.
3. **Check for splits and bonuses before calculating any return.** See below.

## History is not adjusted

Prices are as traded. A bonus or split looks like a crash: RELIANCE closed at 2655.70 on 25 Oct 2024 and 1334.35 on 28 Oct 2024 because of a 1:1 bonus, not a fall.

Compare the ex-dates from `get_corporate_actions` with the period you are using. If one falls inside it, adjust the earlier prices (halve them for a 1:1 bonus, divide by 5 for a face value split from 10 to 2) and say that you did. The 52-week high and low can be affected in the same way.

## Reading the quote

- `delivery_percent` is the share of traded volume taken for delivery rather than squared off the same day. It is final only after the close.
- `best_5_buy` and `best_5_sell` are empty outside market hours. That is normal.
- `close` is missing until the session ends. Use `last_price`.
- Compare today's volume with the average from the history before calling it high or low. During the session today's volume is partial, so say so.

## Answer

Start with the price, the change and the time of the data. Then cover the trend over the period, where the price sits in its 52-week range, volume and delivery, and any recent or upcoming corporate action. Keep facts apart from interpretation, and don't tell the user to buy or sell.

If a tool returns an error, report it. Don't replace missing figures with remembered ones.
