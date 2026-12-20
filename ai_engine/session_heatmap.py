#!/usr/bin/env python3
"""
AegisQuant AI — Hour-of-Day & Trading Session Win-Rate Heatmap
Analyzes historical trade outcomes by UTC hour and market session to identify
peak profitability windows and chop hours.
"""

import os
from typing import Dict, Any, List
import pandas as pd


def _classify_session(hour: int) -> str:
    if 0 <= hour <= 7:
        return "Asian (00-07 UTC)"
    if 8 <= hour <= 12:
        return "London (08-12 UTC)"
    if 13 <= hour <= 16:
        return "London/NY Overlap (13-16 UTC)"
    if 17 <= hour <= 20:
        return "New York (17-20 UTC)"
    return "Late Off-Hours (21-23 UTC)"


def compute_session_heatmap(csv_path: str, lookback: int = 300) -> Dict[str, Any]:
    """
    Groups closed trades by hour of day and market session.
    """
    if not os.path.exists(csv_path):
        return {"hours": [], "sessions": [], "best_hour": None, "worst_hour": None}

    try:
        df = pd.read_csv(csv_path)
        df["Profit"] = pd.to_numeric(df["Profit"], errors="coerce")
        df["dt"] = pd.to_datetime(df["OpenTime"], format="%Y.%m.%d %H:%M", errors="coerce")
        df = df.dropna(subset=["Profit", "dt"]).tail(lookback)

        if df.empty:
            return {"hours": [], "sessions": [], "best_hour": None, "worst_hour": None}

        df["Hour"] = df["dt"].dt.hour.astype(int)
        df["Session"] = df["Hour"].apply(_classify_session)

        hours_out: List[Dict[str, Any]] = []
        for hr, grp in df.groupby("Hour"):
            total = int(len(grp))
            wins = int((grp["Profit"] > 0).sum())
            wr = round((wins / total) * 100.0, 1) if total > 0 else 0.0
            pnl = round(float(grp["Profit"].sum()), 2)
            hours_out.append({
                "hour_utc": int(hr),
                "label": f"{int(hr):02d}:00",
                "trades": total,
                "win_rate": wr,
                "net_pnl": pnl
            })
        hours_out.sort(key=lambda x: x["hour_utc"])

        sessions_out: List[Dict[str, Any]] = []
        for sess, grp in df.groupby("Session"):
            total = int(len(grp))
            wins = int((grp["Profit"] > 0).sum())
            wr = round((wins / total) * 100.0, 1) if total > 0 else 0.0
            pnl = round(float(grp["Profit"].sum()), 2)
            sessions_out.append({
                "session": sess,
                "trades": total,
                "win_rate": wr,
                "net_pnl": pnl
            })
        sessions_out.sort(key=lambda x: x["net_pnl"], reverse=True)

        ranked_hours = sorted(hours_out, key=lambda x: x["net_pnl"], reverse=True)
        return {
            "total_trades": int(len(df)),
            "hours": hours_out,
            "sessions": sessions_out,
            "best_hour": ranked_hours[0] if ranked_hours else None,
            "worst_hour": ranked_hours[-1] if ranked_hours else None
        }
    except Exception as e:
        return {"hours": [], "sessions": [], "best_hour": None, "worst_hour": None, "error": str(e)}

