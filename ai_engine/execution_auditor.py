#!/usr/bin/env python3
"""
AegisQuant AI — Live Execution Slippage & Broker Latency Auditor
Parses MT5 terminal deal logs and trade history to quantify order fill latency (ms),
spread cost per symbol, and overall broker execution quality.
"""

import os
import re
import glob
from typing import Dict, Any, List
import pandas as pd


def audit_broker_execution(
    term_logs_dir: str,
    trade_log_csv: str,
    max_logs: int = 5
) -> Dict[str, Any]:
    """
    Audits recent MT5 terminal logs for order execution latency (ms)
    and trade_log.csv for per-symbol spread and fill quality.
    """
    latencies_ms: List[float] = []
    recent_fills: List[Dict[str, Any]] = []

    if os.path.exists(term_logs_dir):
        logs = sorted(
            glob.glob(os.path.join(term_logs_dir, "*.log")),
            key=os.path.getmtime,
            reverse=True
        )[:max_logs]

        done_pattern = re.compile(
            r"(\d{2}:\d{2}:\d{2}\.\d+).*?order #\d+ (buy|sell)\s+([0-9\.]+).*?(\S+) at ([0-9\.]+) done in ([0-9\.]+) ms",
            re.IGNORECASE
        )

        for log_path in logs:
            try:
                with open(log_path, "rb") as f:
                    lines = f.read().decode("utf-16", errors="ignore").splitlines()
                for line in lines:
                    m = done_pattern.search(line)
                    if m:
                        ms_val = float(m.group(6))
                        latencies_ms.append(ms_val)
                        recent_fills.append({
                            "time": m.group(1),
                            "side": m.group(2).upper(),
                            "lot": float(m.group(3)),
                            "symbol": m.group(4),
                            "price": float(m.group(5)),
                            "latency_ms": round(ms_val, 2)
                        })
            except Exception:
                continue

    avg_lat = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0
    max_lat = round(max(latencies_ms), 2) if latencies_ms else 0.0
    min_lat = round(min(latencies_ms), 2) if latencies_ms else 0.0

    # Per-symbol spread & PnL summary from trade_log.csv
    symbol_stats: List[Dict[str, Any]] = []
    if os.path.exists(trade_log_csv):
        try:
            df = pd.read_csv(trade_log_csv, names=["Time", "Symbol", "Entry", "Exit", "Spread", "Profit"], header=None)
            # Drop header row if present
            df["Profit"] = pd.to_numeric(df["Profit"], errors="coerce")
            df["Spread"] = pd.to_numeric(df["Spread"], errors="coerce")
            df = df.dropna(subset=["Profit", "Spread"])
            recent_df = df.tail(100)
            for sym, grp in recent_df.groupby("Symbol"):
                symbol_stats.append({
                    "symbol": str(sym),
                    "trades": int(len(grp)),
                    "avg_spread_pts": round(float(grp["Spread"].mean()), 1),
                    "net_pnl": round(float(grp["Profit"].sum()), 2)
                })
            symbol_stats.sort(key=lambda x: x["trades"], reverse=True)
        except Exception:
            pass

    if avg_lat == 0.0:
        grade = "N/A"
        status = "NO RECENT FILLS RECORDED"
    elif avg_lat <= 250.0:
        grade = "A+"
        status = f"OPTIMAL EXECUTION ({avg_lat} ms avg fill)"
    elif avg_lat <= 450.0:
        grade = "B"
        status = f"MODERATE LATENCY ({avg_lat} ms avg fill)"
    else:
        grade = "C"
        status = f"HIGH LATENCY WARNING ({avg_lat} ms avg fill)"

    return {
        "total_fills_audited": len(latencies_ms),
        "avg_latency_ms": avg_lat,
        "min_latency_ms": min_lat,
        "max_latency_ms": max_lat,
        "execution_grade": grade,
        "status": status,
        "recent_fills": recent_fills[-10:][::-1],
        "symbol_spread_stats": symbol_stats[:8]
    }

