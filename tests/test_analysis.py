from nseindia_mcp.analysis import analyze_option_chain, calculate_max_pain


def side(oi, change=0, volume=0, iv=None):
    return {"oi": oi, "change_in_oi": change, "volume": volume, "iv": iv}


CHAIN = {
    "symbol": "X", "underlying_value": 104, "expiry": "29-Dec-2026", "timestamp": "now",
    "strikes": [
        {"strike_price": 90, "pe": side(10, 5, 10)},
        {"strike_price": 100, "ce": side(10, -3, 20, 15.0), "pe": side(30, 8, 20, 16.0)},
        {"strike_price": 110, "ce": side(40, 7, 20)},
    ],
}


def test_max_pain():
    # Writers pay 90: 10*30 = 300; 100: 0; 110: 10*10 = 100
    assert calculate_max_pain(CHAIN["strikes"]) == 100


def test_analysis():
    result = analyze_option_chain(CHAIN)
    assert (result["total_ce_oi"], result["total_pe_oi"], result["pcr_oi"]) == (50, 40, 0.8)
    assert result["pcr_volume"] == 0.75
    assert result["sentiment"].startswith("bearish")
    assert (result["max_pain"], result["max_pain_distance_pct"]) == (100, -3.85)
    assert [r["strike"] for r in result["support_levels_by_pe_oi"]] == [100, 90]
    assert [r["strike"] for r in result["resistance_levels_by_ce_oi"]] == [110, 100]
    assert [r["strike"] for r in result["top_ce_oi_buildup"]] == [110]  # only increases
    assert result["atm_implied_volatility"][0] == {"strike": 100, "ce_iv": 15.0, "pe_iv": 16.0}


def test_analysis_without_open_interest():
    chain = {**CHAIN, "strikes": [{"strike_price": 100, "ce": side(0), "pe": side(0)}]}
    result = analyze_option_chain(chain)
    assert result["pcr_oi"] is result["max_pain"] is result["sentiment"] is None
