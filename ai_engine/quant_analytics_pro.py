#!/usr/bin/env python3
"""
AegisQuant AI — Advanced Quant Analytics Suite
Provides:
1. Win/Loss Streak & Post-Loss Cooldown Effectiveness Tracker
2. Monthly Trading P&L Calendar (Daily Heat-Grid)
3. Lot-Size Scaling & Risk Matrix (0.01 vs 0.02 vs 0.03)
4. Custom Date-Range Performance Statement
5. Live Spread & Volatility Watchlist
"""

import os
from typing import Dict, Any, List, Optional
import pandas as pd


def _read_trades(trade_log_csv: str) -> pd.DataFrame:
    if not os.path.exists(trade_log_csv):
        return pd.DataFrame()
    df = pd.read_csv(
        trade_log_csv,
        names=["Time", "Symbol", "Entry", "Exit", "Spread", "Profit"],
        header=None
    )
    df["Profit"] = pd.to_numeric(df["Profit"], errors="coerce")
    df["Spread"] = pd.to_numeric(df["Spread"], errors="coerce")
    df["dt"] = pd.to_datetime(df["Time"], format="%Y.%m.%d %H:%M", errors="coerce")
    return df.dropna(subset=["Profit"]).reset_index(drop=True)


def compute_streak_analytics(trade_log_csv: str) -> Dict[str, Any]:
    df = _read_trades(trade_log_csv)
    if df.empty:
        return {"longest_win_streak": 0, "longest_loss_streak": 0, "current_streak": "0", "post_loss_win_rate": 0.0}

    profits = df["Profit"].values
    max_w = max_l = cur_w = cur_l = 0
    post_loss_outcomes = []

    for i, p in enumerate(profits):
        if p > 0:
            cur_w += 1
            cur_l = 0
            max_w = max(max_w, cur_w)
        elif p < 0:
            cur_l += 1
            cur_w = 0
            max_l = max(max_l, cur_l)
        if i > 0 and profits[i - 1] < 0:
            post_loss_outcomes.append(1 if p > 0 else 0)

    cur_label = f"+{cur_w}W" if cur_w > 0 else (f"-{cur_l}L" if cur_l > 0 else "0")
    post_loss_wr = round(sum(post_loss_outcomes) / len(post_loss_outcomes) * 100.0, 1) if post_loss_outcomes else 0.0

    return {
        "total_trades": int(len(profits)),
        "longest_win_streak": max_w,
        "longest_loss_streak": max_l,
        "current_streak": cur_label,
        "post_loss_win_rate": post_loss_wr,
        "post_loss_sample_count": len(post_loss_outcomes)
    }


def compute_daily_pnl_calendar(trade_log_csv: str, days: int = 31) -> Dict[str, Any]:
    df = _read_trades(trade_log_csv).dropna(subset=["dt"])
    if df.empty:
        return {"days": [], "green_days": 0, "red_days": 0}

    df["Date"] = df["dt"].dt.strftime("%Y-%m-%d")
    daily_rows: List[Dict[str, Any]] = []
    for d_str, grp in df.groupby("Date"):
        pnl = round(float(grp["Profit"].sum()), 2)
        wins = int((grp["Profit"] > 0).sum())
        losses = int((grp["Profit"] < 0).sum())
        daily_rows.append({
            "date": d_str,
            "trades": int(len(grp)),
            "wins": wins,
            "losses": losses,
            "net_pnl": pnl
        })

    daily_rows.sort(key=lambda x: x["date"])
    recent_days = daily_rows[-days:]
    return {
        "days": recent_days,
        "green_days": sum(1 for d in recent_days if d["net_pnl"] > 0),
        "red_days": sum(1 for d in recent_days if d["net_pnl"] < 0)
    }


def compute_lot_scaling_matrix(
    balance: float = 36.58,
    win_rate_pct: float = 65.0,
    avg_win_001: float = 0.85,
    avg_loss_001: float = 1.20
) -> Dict[str, Any]:
    wr = max(0.1, min(0.95, win_rate_pct / 100.0))
    ev_001 = (wr * avg_win_001) - ((1.0 - wr) * avg_loss_001)
    rows = []
    for lot in (0.01, 0.02, 0.03):
        mult = lot / 0.01
        proj_50 = round(ev_001 * mult * 50.0, 2)
        three_loss_dd = round(avg_loss_001 * mult * 3.0, 2)
        dd_pct = round((three_loss_dd / max(1.0, balance)) * 100.0, 1)
        rows.append({
            "lot": lot,
            "est_50_trade_pnl": proj_50,
            "three_loss_dd_usd": three_loss_dd,
            "three_loss_dd_pct": dd_pct,
            "recommended": (lot == 0.01 and balance < 50.0) or (lot == 0.02 and 50.0 <= balance < 100.0) or (lot == 0.03 and balance >= 100.0)
        })
    return {"balance": round(balance, 2), "matrix": rows}


def generate_date_range_statement(
    trade_log_csv: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> Dict[str, Any]:
    df = _read_trades(trade_log_csv).dropna(subset=["dt"])
    if df.empty:
        return {"trades": 0, "net_pnl": 0.0, "profit_factor": 0.0, "by_symbol": []}

    if start_date:
        df = df[df["dt"] >= pd.to_datetime(start_date, errors="coerce")]
    if end_date:
        df = df[df["dt"] <= pd.to_datetime(end_date, errors="coerce") + pd.Timedelta(days=1)]

    if df.empty:
        return {"trades": 0, "net_pnl": 0.0, "profit_factor": 0.0, "by_symbol": []}

    gross_p = round(float(df[df["Profit"] > 0]["Profit"].sum()), 2)
    gross_l = round(abs(float(df[df["Profit"] < 0]["Profit"].sum())), 2)
    pf = round(gross_p / gross_l, 2) if gross_l > 0 else (9.99 if gross_p > 0 else 0.0)
    by_sym = [
        {"symbol": str(s), "trades": int(len(g)), "net_pnl": round(float(g["Profit"].sum()), 2)}
        for s, g in df.groupby("Symbol")
    ]
    by_sym.sort(key=lambda x: x["net_pnl"], reverse=True)
    return {
        "trades": int(len(df)),
        "gross_profit": gross_p,
        "gross_loss": gross_l,
        "net_pnl": round(gross_p - gross_l, 2),
        "profit_factor": pf,
        "by_symbol": by_sym
    }


def get_spread_watchlist(trade_log_csv: str, max_spread_pts: float = 15.0) -> Dict[str, Any]:
    df = _read_trades(trade_log_csv).dropna(subset=["Spread"]).tail(100)
    if df.empty:
        return {"max_spread_pts": max_spread_pts, "symbols": []}
    rows = []
    for sym, grp in df.groupby("Symbol"):
        avg_sp = round(float(grp["Spread"].mean()), 1)
        rows.append({
            "symbol": str(sym),
            "avg_spread_pts": avg_sp,
            "within_fx_cap": avg_sp <= max_spread_pts
        })
    rows.sort(key=lambda x: x["avg_spread_pts"])
    return {"max_spread_pts": max_spread_pts, "symbols": rows}

