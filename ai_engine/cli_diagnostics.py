#!/usr/bin/env python3
"""
AegisQuant AI — Unified CLI Diagnostics & Integrity Checker
Verifies MT5 Build 6230 binary integrity, ONNX brain availability,
live account telemetry, and SQLite audit database health.
"""

import os
import json
import sqlite3
import subprocess
from typing import Dict, Any
from ai_engine.database import DB_PATH

EXPECTED_BUILD_6230_SIZE = 121825224


def run_cli_diagnostics() -> Dict[str, Any]:
    xm_dir = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5")
    terminal_exe = os.path.join(xm_dir, "terminal64.exe")
    onnx_path = os.path.join(xm_dir, "MQL5", "Files", "ai_brain.onnx")
    live_acc_path = os.path.join(xm_dir, "MQL5", "Files", "live_account.json")

    mt5_running = False
    try:
        out = subprocess.check_output(["pgrep", "-f", "terminal64.exe"], text=True).strip()
        mt5_running = bool(out)
    except Exception:
        mt5_running = False

    exe_size = os.path.getsize(terminal_exe) if os.path.exists(terminal_exe) else 0
    build_6230_ok = (exe_size == EXPECTED_BUILD_6230_SIZE)

    onnx_ok = os.path.exists(onnx_path) and os.path.getsize(onnx_path) > 0

    telemetry = {}
    if os.path.exists(live_acc_path):
        try:
            with open(live_acc_path, "r") as f:
                telemetry = json.load(f)
        except Exception:
            pass

    db_ok = False
    if os.path.exists(DB_PATH):
        try:
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute("SELECT 1").fetchone()
            db_ok = True
        except Exception:
            db_ok = False

    return {
        "mt5_running": mt5_running,
        "build_6230_verified": build_6230_ok,
        "onnx_brain_ready": onnx_ok,
        "sqlite_db_ok": db_ok,
        "balance": telemetry.get("balance"),
        "equity": telemetry.get("equity"),
        "status": "ALL_SYSTEMS_GO" if (onnx_ok and db_ok) else "CHECK_REQUIRED"
    }


if __name__ == "__main__":
    print(json.dumps(run_cli_diagnostics(), indent=2))

