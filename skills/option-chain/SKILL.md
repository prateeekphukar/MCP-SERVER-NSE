---
name: option-chain
description: Analyse the option chain of NIFTY, BANKNIFTY or an NSE F&O stock - PCR, max pain, open interest support and resistance, OI buildup and implied volatility. Use when the user asks about Indian options, open interest, PCR, max pain, IV, expiry or option levels.
argument-hint: "[symbol] [expiry]"
---

# Option chain

Use the tools of the `nse` MCP server.

1. **Pick the expiry.** Call `get_expiry_dates`. Tools default to the nearest expiry. If that is today or the next trading day, analyse the following expiry too, because open interest on an expiring contract is about to disappear. NIFTY has weekly expiries, while BANKNIFTY and stocks have monthly ones.
2. **Call `get_option_chain_analysis`** for each expiry. It already includes PCR, max pain, OI levels, buildup and ATM IV, so don't also call `get_pcr`, `get_max_pain`, `get_oi_analysis` or `get_iv_data`.
3. **Add only what the question needs:** `get_option_chain` for prices near the spot, `get_options_for_strike` for one strike, `get_futures` for the futures premium, `get_india_vix` for context on index options.

Index symbols here are `NIFTY`, `BANKNIFTY`, `FINNIFTY`, `MIDCPNIFTY` and `NIFTYNXT50`, not `NIFTY 50`.

## Reading the numbers

- OI and volume are in contracts, not shares. Bid and ask quantities are in units.
- High put OI is read as support and high call OI as resistance, on the assumption that writers defend those strikes. It is a convention, not a guarantee.
- Rising OI shows new positions but not who opened them. Read it with the price change of that option: OI up and price down suggests writing, OI up and price up suggests buying.
- The `sentiment` label comes only from PCR by OI, using fixed cut-offs. Quote the PCR itself, and don't present the label as a forecast.
- Max pain means little when expiry is weeks away.
- A missing IV means NSE didn't publish one. It isn't zero.
- Check `timestamp`. After the close, the chain shows the last session.

## Answer

Give the spot price, expiry and data time first. Then PCR with its raw OI totals, max pain and its distance from spot, the top support and resistance strikes, notable OI buildup, and ATM IV. Point out signals that disagree with each other. Describe positioning, and don't recommend a trade.

If a tool returns an error, report it. Don't estimate missing figures.
