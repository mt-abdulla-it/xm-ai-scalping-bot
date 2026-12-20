#!/usr/bin/env python3
"""
AegisQuant AI — Quant & Risk Utilities Suite
Provides:
1. Underwater Drawdown Curve (% below peak)
2. Interactive Position Size, Margin & Shield Calculator
3. Elder Triple-Screen Confluence Matrix (M5 / M15 / H1)
4. Custom Balance / Win-Rate Alert Rule Evaluator
5. One-Click Strategy Preset Switcher
"""

import os
from typing import Dict, Any, List
import numpy as np
import pandas as pd
from ai_engine.config_manager import update_ea_config

PRESETS: Dict[str, Dict[str, Any]] = {
    "micro_shield": {
        "use_onnx_ai": True,
        "onnx_min_prob": 0.55,
        "kaufman_er_threshold": 0.40,
        "trailing_stop_atr": 2.0,
        "hard_loss_shield_usd": 1.50,
        "max_spread_points": 15,
        "max_lot_cap": 0.01,
        "auto_breakeven_atr": 1.5,
        "news_blackout_minutes": 15,
        "allowed_symbols": "EURUSD,GBPUSD,USDJPY"
    },
    "balanced_scalper": {
        "use_onnx_ai": True,
        "onnx_min_prob": 0.55,
        "kaufman_er_threshold": 0.35,
        "trailing_stop_atr": 2.0,
        "hard_loss_shield_usd": 2.50,
        "max_spread_points": 20,
        "max_lot_cap": 0.03,
        "auto_breakeven_atr": 1.5,
        "news_blackout_minutes": 15,
        "allowed_symbols": "EURUSD,GBPUSD,USDJPY,US500Cash"
    },
    "prop_firm_safe": {
        "use_onnx_ai": True,
        "onnx_min_prob": 0.60,
        "kaufman_er_threshold": 0.42,
        "trailing_stop_atr": 2.5,
        "hard_loss_shield_usd": 2.00,
        "max_spread_points": 15,
        "max_lot_cap": 0.02,
        "auto_breakeven_atr": 1.25,
        "news_blackout_minutes": 30,
        "allowed_symbols": "EURUSD,GBPUSD,USDJPY"
    }
}


def compute_underwater_curve(csv_path: str, current_balance: float = 36.58, lookback: int = 60) -> Dict[str, Any]:
    if not os.path.exists(csv_path):
        return {"labels": [], "drawdown_pct": [], "max_underwater_pct": 0.0}
    try:
        df = pd.read_csv(csv_path)
        df["Profit"] = pd.to_numeric(df["Profit"], errors="coerce")
        df = df.dropna(subset=["Profit"]).tail(lookback)
        if df.empty:
            return {"labels": [], "drawdown_pct": [], "max_underwater_pct": 0.0}

        profits = df["Profit"].values
        start_eq = max(1.0, current_balance - float(np.sum(profits)))
        equity = start_eq + np.cumsum(profits)
        peaks = np.maximum.accumulate(equity)
        uw_pct = [round(-float((p - e) / p * 100.0) if p > 0 else 0.0, 2) for p, e in zip(peaks, equity)]
        labels = [str(t)[-11:] for t in df.get("OpenTime", range(len(uw_pct)))]
        return {
            "labels": labels,
            "drawdown_pct": uw_pct,
            "max_underwater_pct": min(uw_pct) if uw_pct else 0.0
        }
    except Exception:
        return {"labels": [], "drawdown_pct": [], "max_underwater_pct": 0.0}


def calculate_position_size(
    balance: float,
    risk_pct: float,
    sl_pips: float,
    symbol: str = "EURUSD",
    max_shield_usd: float = 1.50
) -> Dict[str, Any]:
    balance = max(1.0, float(balance))
    risk_pct = max(0.1, min(10.0, float(risk_pct)))
    sl_pips = max(1.0, float(sl_pips))
    sym = symbol.upper()

    # Approximate $ per pip for 1.00 standard lot
    pip_val_per_lot = 10.0
    if "JPY" in sym:
        pip_val_per_lot = 6.5
    elif "US100" in sym or "US500" in sym:
        pip_val_per_lot = 1.0
    elif "BTC" in sym:
        pip_val_per_lot = 1.0

    allowed_risk_usd = round(balance * (risk_pct / 100.0), 2)
    raw_lot = allowed_risk_usd / (sl_pips * pip_val_per_lot)
    lot = max(0.01, round(raw_lot, 2))
    if balance < 200.0:
        lot = min(lot, 0.03)

    actual_risk_usd = round(lot * sl_pips * pip_val_per_lot, 2)
    est_margin_usd = round(lot * (250.0 if "BTC" in sym else 35.0), 2)
    passes_shield = actual_risk_usd <= max_shield_usd

    return {
        "symbol": symbol,
        "balance": round(balance, 2),
        "recommended_lot": lot,
        "actual_risk_usd": actual_risk_usd,
        "est_margin_usd": est_margin_usd,
        "passes_hard_shield": passes_shield,
        "shield_limit_usd": max_shield_usd
    }


def get_triple_screen_confluence(csv_path: str) -> Dict[str, Any]:
    """
    Computes directional bias across M5, M15, and H1 proxies from recent trade telemetry.
    """
    rsi_val = 50.0
    macd_val = 0.0
    if os.path.exists(csv_path):
        try:
            df = pd.read_csv(csv_path).tail(15)
            if not df.empty:
                rsi_val = float(pd.to_numeric(df["RSI"], errors="coerce").dropna().mean())
                macd_val = float(pd.to_numeric(df["MACD"], errors="coerce").dropna().mean())
        except Exception:
            pass

    h1_bias = "BULLISH" if rsi_val >= 52 else ("BEARISH" if rsi_val <= 48 else "NEUTRAL")
    m15_bias = "BULLISH" if macd_val > 0 else ("BEARISH" if macd_val < 0 else "NEUTRAL")
    m5_bias = "BULLISH" if (rsi_val > 50 and macd_val > 0) else ("BEARISH" if (rsi_val < 50 and macd_val < 0) else "WAIT")

    aligned = (h1_bias == m15_bias == m5_bias) and h1_bias != "NEUTRAL"
    return {
        "avg_rsi": round(rsi_val, 2),
        "avg_macd": round(macd_val, 6),
        "screens": {
            "H1_Trend": h1_bias,
            "M15_Wave": m15_bias,
            "M5_Entry": m5_bias
        },
        "confluence_status": f"ALIGNED {h1_bias}" if aligned else "MIXED / WAIT FOR ALIGNMENT"
    }


def evaluate_alert_rules(
    balance: float,
    win_rate: float,
    min_balance: float = 30.0,
    target_balance: float = 50.0,
    min_win_rate: float = 40.0
) -> Dict[str, Any]:
    alerts: List[Dict[str, str]] = []
    if balance <= min_balance:
        alerts.append({"level": "CRITICAL", "message": f"Balance ${balance:.2f} <= Floor ${min_balance:.2f}"})
    if balance >= target_balance:
        alerts.append({"level": "SUCCESS", "message": f"Balance ${balance:.2f} reached Target ${target_balance:.2f}!"})
    if win_rate < min_win_rate:
        alerts.append({"level": "WARNING", "message": f"Session Win Rate {win_rate:.1f}% < {min_win_rate:.1f}%"})
    return {
        "alert_count": len(alerts),
        "alerts": alerts,
        "status": alerts[0]["message"] if alerts else "ALL THRESHOLDS NOMINAL"
    }


def apply_strategy_preset(preset_name: str) -> Dict[str, Any]:
    key = preset_name.strip().lower()
    if key not in PRESETS:
        return {"success": False, "error": f"Unknown preset '{preset_name}'", "available": list(PRESETS.keys())}
    res = update_ea_config(PRESETS[key])
    res["preset_applied"] = key
    return res

