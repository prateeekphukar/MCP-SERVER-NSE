# Changelog

## 0.3.0

- The repository is now a Claude Code plugin, with skills for market wraps, stock snapshots and option chains.
- Timeouts, HTTP 429 and server errors are retried once.
- A change in NSE's response format is reported as such instead of as a missing key.
- `get_multiple_quotes` accepts at most 20 symbols per call.
- All tools are marked read-only.
- Requires `mcp` 1.23 or later. Older versions crash with current `pydantic` releases.
- Removed the unused dependencies `pandas`, `aiohttp`, `beautifulsoup4`, `lxml` and `python-dateutil`.

## 0.2.0

- First working MCP server: 33 tools and 4 resources over stdio.
- Moved to the endpoints NSE serves now. Quotes, history, search and most active work again.
- **Breaking:** client methods raise `NSEError` instead of returning `None` or an empty list.
- **Breaking:** `get_option_chain` returns one expiry in a new format that includes IV.
- **Breaking:** `get_etfs` replaces `get_mf_schemes`, and `get_mf_nav` is removed.

## 0.1.0

- Async Python client for NSE data.
