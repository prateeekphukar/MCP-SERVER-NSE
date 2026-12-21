"""Option chain analytics: PCR, max pain, OI levels and ATM IV.

Pure functions over the dict returned by NSEClient.get_option_chain().
"""

from typing import Any, Dict, List


def calculate_max_pain(strikes: List[Dict[str, Any]]) -> float:
    """Strike at which option writers pay out the least at expiry."""
    calls = [(s["strike_price"], s.get("ce", {}).get("oi", 0)) for s in strikes]
    puts = [(s["strike_price"], s.get("pe", {}).get("oi", 0)) for s in strikes]

    def payout(price: float) -> float:
        return (
            sum((price - k) * oi for k, oi in calls if price > k)
            + sum((k - price) * oi for k, oi in puts if price < k)
        )

    return min(sorted(s["strike_price"] for s in strikes), key=payout)


def _top(strikes: List[Dict[str, Any]], side: str, field: str, limit: int = 5) -> List[Dict[str, Any]]:
    """Strikes with the largest positive `field` on one side of the chain."""
    rows = [
        {"strike": s["strike_price"], "oi": s[side]["oi"], "change_in_oi": s[side]["change_in_oi"]}
        for s in strikes
        if side in s and s[side][field] > 0
    ]
    return sorted(rows, key=lambda r: r[field], reverse=True)[:limit]


def _sentiment(pcr_oi: float) -> str:
    if pcr_oi > 1.3:
        return "bullish (heavy put writing)"
    if pcr_oi > 0.9:
        return "neutral (balanced OI)"
    if pcr_oi > 0.5:
        return "bearish (call writing dominates)"
    return "strongly bearish (very heavy call writing)"


def analyze_option_chain(chain: Dict[str, Any]) -> Dict[str, Any]:
    """Summarise a single-expiry option chain."""
    strikes = chain["strikes"]
    spot = chain["underlying_value"]

    def total(side: str, field: str) -> int:
        return sum(s[side][field] for s in strikes if side in s)

    ce_oi, pe_oi = total("ce", "oi"), total("pe", "oi")
    ce_vol, pe_vol = total("ce", "volume"), total("pe", "volume")
    pcr_oi = round(pe_oi / ce_oi, 4) if ce_oi else None
    max_pain = calculate_max_pain(strikes) if ce_oi or pe_oi else None
    atm = sorted(strikes, key=lambda s: abs(s["strike_price"] - spot))[:3]

    return {
        "symbol": chain["symbol"],
        "underlying_value": spot,
        "expiry": chain["expiry"],
        "timestamp": chain["timestamp"],
        "pcr_oi": pcr_oi,
        "pcr_volume": round(pe_vol / ce_vol, 4) if ce_vol else None,
        "sentiment": _sentiment(pcr_oi) if pcr_oi is not None else None,
        "max_pain": max_pain,
        "max_pain_distance_pct": round((max_pain - spot) / spot * 100, 2) if max_pain else None,
        "total_ce_oi": ce_oi,
        "total_pe_oi": pe_oi,
        "support_levels_by_pe_oi": _top(strikes, "pe", "oi"),
        "resistance_levels_by_ce_oi": _top(strikes, "ce", "oi"),
        "top_ce_oi_buildup": _top(strikes, "ce", "change_in_oi"),
        "top_pe_oi_buildup": _top(strikes, "pe", "change_in_oi"),
        "atm_implied_volatility": [
            {
                "strike": s["strike_price"],
                "ce_iv": s.get("ce", {}).get("iv"),
                "pe_iv": s.get("pe", {}).get("iv"),
            }
            for s in atm
        ],
    }
