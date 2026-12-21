# Contributing

Issues and pull requests are welcome.

## Setup

```bash
git clone https://github.com/prateeekphukar/MCP-SERVER-NSE.git
cd MCP-SERVER-NSE
pip install -e ".[dev]"
pytest
```

The tests run offline against recorded NSE responses. `python live_check.py` checks every data source against the live site. Run it only when you need to, because it sends real requests to NSE.

## Before you open a pull request

- Run `pytest` and `ruff check .`. CI runs both.
- Add a test for a bug you fix.
- If you add or rename a tool, update the README and `docs/index.html`. A test checks the website's list.
- Raise `NSEError` when NSE sends nothing usable. Never fill a gap with zero or an estimate.
- Don't raise the default rate limit or add ways around NSE's blocking.
