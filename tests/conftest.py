"""Offline tests: a fake NSE serves real responses recorded on 21 December 2026."""
import asyncio
import json
from pathlib import Path

import httpx
import pytest

from nseindia_mcp.cache import api_cache
from nseindia_mcp.client import QUOTE_API, NSEClient

FIXTURES = Path(__file__).parent / "fixtures"

ROUTES = {
    (QUOTE_API, "getSymbolData"): "quote",
    (QUOTE_API, "getMetaData"): "metadata",
    (QUOTE_API, "getSymbolDerivativesData"): "derivatives",
    ("/api/option-chain-contract-info", None): "option_contracts",
    ("/api/option-chain-v3", None): "option_chain",
    ("/api/live-analysis-variations", "gainers"): "gainers",
    ("/api/live-analysis-variations", "loosers"): "losers",
    ("/api/marketStatus", None): "market_status",
    ("/api/corporates-corporateActions", "equities"): "corporate_actions",
    ("/api/allIndices", None): "all_indices",
    ("/api/equity-stock-indices", "NIFTY 50"): "index_constituents",
    ("/api/snapshot-capital-market-largedeal", None): "large_deals",
    ("/api/NextApi/globalSearch/equity", None): "search",
}


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


class FakeNSE:
    """Serves the recorded responses. Set `override` to answer a path differently."""

    def __init__(self):
        self.requests = []
        self.cookies = []
        self.override = {}

    async def handle(self, request):
        await asyncio.sleep(0)  # let concurrent calls interleave, as on a real network
        path, params = request.url.path, dict(request.url.params)
        if not path.startswith("/api/"):
            self.requests.append("cookies")
            return httpx.Response(200, headers={"set-cookie": "nsit=1; Path=/"})
        self.requests.append((path, params))
        self.cookies.append(request.headers.get("cookie"))
        if path in self.override:
            answer = self.override[path]
            answer = answer(params) if callable(answer) else answer
            if isinstance(answer, httpx.Response):
                return answer
            if answer is not None:
                return httpx.Response(200, json=answer)
        name = ROUTES.get((path, params.get("functionName") or params.get("index")))
        return httpx.Response(200, json=load(name)) if name else httpx.Response(404)


@pytest.fixture
def nse():
    return FakeNSE()


@pytest.fixture
async def client(nse):
    api_cache.clear()
    client = NSEClient()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(nse.handle))
    yield client
    await client.close()
