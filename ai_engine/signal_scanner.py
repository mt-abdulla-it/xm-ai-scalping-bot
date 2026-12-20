#!/usr/bin/env python3
"""
AegisQuant AI — 6-Pair Live Readiness & Filter Matrix
Evaluates trading readiness for each core symbol against balance guards,
allowed_symbols whitelist, macro news blackouts, and market hours.
"""

from datetime import datetime, timezone
from typing import Dict, Any, List
from ai_engine.config_manager import get_ea_config
from ai_engine.news_sentinel import get_macro_radar_status

CORE_SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "US100Cash", "US500Cash", "BTCUSD"]
HEAVY_PREFIXES = ("US100", "US500", "US30", "BTC", "ETH")


def get_pair_readiness_matrix(balance: float = 36.58) -> Dict[str, Any]:
    """
    Returns readiness status (ARMED / PAUSED / MARKET CLOSED) and reason for all 6 pairs.
    """
    cfg = get_ea_config()
    allowed_raw = str(cfg.get("allowed_symbols", ""))
    allowed_set = {s.strip().upper() for s in allowed_raw.split(",") if s.strip()}
    radar = get_macro_radar_status(int(cfg.get("news_blackout_minutes", 15)))
    blackout = radar.get("is_blackout_active", False)

    now_utc = datetime.now(timezone.utc)
    weekday = now_utc.weekday()  # 5 = Sat, 6 = Sun
    is_weekend = (weekday == 5) or (weekday == 6 and now_utc.hour < 21)

    rows: List[Dict[str, Any]] = []
    for sym in CORE_SYMBOLS:
        sym_up = sym.upper()
        is_crypto = sym_up.startswith(("BTC", "ETH"))
        is_heavy = sym_up.startswith(HEAVY_PREFIXES)

        if blackout:
            state = "PAUSED"
            reason = f"Macro Blackout ({radar.get('active_blackout_event', 'High Impact News')})"
        elif balance < 100.0 and is_heavy:
            state = "PAUSED"
            reason = "Small-Account Guard (<$100)"
        elif allowed_set and sym_up not in allowed_set and not any(sym_up.startswith(a) for a in allowed_set):
            state = "PAUSED"
            reason = "Excluded by Whitelist / Pruner"
        elif is_weekend and not is_crypto:
            state = "CLOSED"
            reason = "Weekend Market Closure"
        else:
            state = "ARMED"
            reason = "Ready (ONNX + Kaufman ER Active)"

        rows.append({
            "symbol": sym,
            "status": state,
            "reason": reason,
            "onnx_enabled": bool(cfg.get("use_onnx_ai", False)),
            "shield_usd": float(cfg.get("hard_loss_shield_usd", 1.50))
        })

    return {
        "balance": round(balance, 2),
        "utc_time": now_utc.strftime("%Y-%m-%d %H:%M UTC"),
        "armed_count": sum(1 for r in rows if r["status"] == "ARMED"),
        "pairs": rows
    }

