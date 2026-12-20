#!/usr/bin/env python3
"""
AegisQuant AI — Per-Symbol Portfolio Attribution & Dynamic Symbol Auto-Pruner
Computes win rate, profit factor, expectancy, and net PnL per symbol, and
optionally prunes underperforming pairs into bot_config.json.
"""

import os
from typing import Dict, Any, List
import pandas as pd
from ai_engine.config_manager import update_ea_config


def _load_trade_log(trade_log_csv: str) -> pd.DataFrame:
    if not os.path.exists(trade_log_csv):
        return pd.DataFrame()
    df = pd.read_csv(
        trade_log_csv,
        names=["Time", "Symbol", "Entry", "Exit", "Spread", "Profit"],
        header=None
    )
    df["Profit"] = pd.to_numeric(df["Profit"], errors="coerce")
    df = df.dropna(subset=["Profit", "Symbol"])
    return df


def compute_symbol_attribution(trade_log_csv: str, lookback: int = 200) -> Dict[str, Any]:
    """
    Computes per-symbol performance metrics (win rate, profit factor, expectancy, net PnL).
    """
    df = _load_trade_log(trade_log_csv)
    if df.empty:
        return {"symbols": [], "best_symbol": None, "worst_symbol": None, "total_trades": 0}

    recent = df.tail(lookback)
    rows: List[Dict[str, Any]] = []

    for sym, grp in recent.groupby("Symbol"):
        profits = grp["Profit"].values
        total = int(len(profits))
        wins_arr = profits[profits > 0]
        losses_arr = profits[profits < 0]

        win_count = int(len(wins_arr))
        loss_count = int(len(losses_arr))
        win_rate = round((win_count / total) * 100.0, 1) if total > 0 else 0.0

        gross_profit = float(wins_arr.sum()) if win_count > 0 else 0.0
        gross_loss = abs(float(losses_arr.sum())) if loss_count > 0 else 0.0
        if gross_loss > 0:
            pf = round(gross_profit / gross_loss, 2)
        else:
            pf = 9.99 if gross_profit > 0 else 0.0

        avg_win = round(float(wins_arr.mean()), 2) if win_count > 0 else 0.0
        avg_loss = round(float(losses_arr.mean()), 2) if loss_count > 0 else 0.0
        expectancy = round(float(profits.mean()), 2)
        net_pnl = round(float(profits.sum()), 2)

        if pf >= 1.3 and net_pnl > 0:
            edge = "STRONG EDGE"
        elif pf < 0.80 and total >= 5:
            edge = "UNDERPERFORMING"
        else:
            edge = "NEUTRAL"

        rows.append({
            "symbol": str(sym),
            "trades": total,
            "wins": win_count,
            "losses": loss_count,
            "win_rate": win_rate,
            "profit_factor": pf,
            "expectancy": expectancy,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "net_pnl": net_pnl,
            "edge_status": edge
        })

    rows.sort(key=lambda r: r["net_pnl"], reverse=True)
    return {
        "total_trades": int(len(recent)),
        "symbols": rows,
        "best_symbol": rows[0]["symbol"] if rows else None,
        "worst_symbol": rows[-1]["symbol"] if rows else None
    }


def prune_underperforming_symbols(
    trade_log_csv: str,
    min_pf: float = 0.80,
    min_trades: int = 5
) -> Dict[str, Any]:
    """
    Evaluates rolling 15-trade performance per symbol and syncs an allowed_symbols
    whitelist to bot_config.json excluding pairs below min_pf.
    """
    df = _load_trade_log(trade_log_csv)
    if df.empty:
        return {"success": False, "allowed_symbols": [], "pruned_symbols": [], "reason": "No trade history"}

    allowed: List[str] = []
    pruned: List[Dict[str, Any]] = []

    for sym, grp in df.groupby("Symbol"):
        tail_grp = grp.tail(15)
        profits = tail_grp["Profit"].values
        total = len(profits)
        gross_profit = float(profits[profits > 0].sum())
        gross_loss = abs(float(profits[profits < 0].sum()))
        pf = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (9.99 if gross_profit > 0 else 0.0)

        if total >= min_trades and pf < min_pf:
            pruned.append({"symbol": str(sym), "rolling_pf": pf, "trades": total})
        else:
            allowed.append(str(sym))

    allowed_str = ",".join(sorted(allowed))
    sync_res = update_ea_config({"allowed_symbols": allowed_str})

    return {
        "success": True,
        "allowed_symbols": sorted(allowed),
        "pruned_symbols": pruned,
        "synced_to_mt5": sync_res.get("synced_to_mt5", False)
    }

