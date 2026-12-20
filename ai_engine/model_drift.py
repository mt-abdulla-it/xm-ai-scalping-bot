#!/usr/bin/env python3
"""
AegisQuant AI — ONNX Model Drift Detector & One-Click Retrain Engine
Monitors rolling live win-rate against training baseline and triggers walk-forward retraining.
"""

import os
import sys
import subprocess
from typing import Dict, Any
import pandas as pd

BASELINE_ACCURACY = 74.95


def evaluate_model_drift(csv_path: str, model_path: str) -> Dict[str, Any]:
    """
    Compares recent rolling trade win-rates against the ONNX training baseline
    to detect concept or market-regime drift.
    """
    model_exists = os.path.exists(model_path)
    model_size_kb = round(os.path.getsize(model_path) / 1024.0, 1) if model_exists else 0.0

    if not os.path.exists(csv_path):
        return {
            "model_exists": model_exists,
            "model_size_kb": model_size_kb,
            "baseline_accuracy": BASELINE_ACCURACY,
            "rolling_win_rate_20": 0.0,
            "rolling_win_rate_50": 0.0,
            "drift_pct": 0.0,
            "total_samples": 0,
            "status": "NO TRAINING DATA FOUND",
            "retrain_recommended": False
        }

    try:
        df = pd.read_csv(csv_path)
        df["Profit"] = pd.to_numeric(df["Profit"], errors="coerce")
        df = df.dropna(subset=["Profit"])
        total_samples = int(len(df))

        if total_samples == 0:
            return {
                "model_exists": model_exists,
                "model_size_kb": model_size_kb,
                "baseline_accuracy": BASELINE_ACCURACY,
                "rolling_win_rate_20": 0.0,
                "rolling_win_rate_50": 0.0,
                "drift_pct": 0.0,
                "total_samples": 0,
                "status": "INSUFFICIENT SAMPLES",
                "retrain_recommended": False
            }

        last_20 = df.tail(20)
        last_50 = df.tail(50)
        wr_20 = round(float((last_20["Profit"] > 0).mean() * 100.0), 2)
        wr_50 = round(float((last_50["Profit"] > 0).mean() * 100.0), 2)
        drift_pct = round(wr_20 - BASELINE_ACCURACY, 2)

        if wr_20 < 45.0 and total_samples >= 20:
            status = "DRIFT ALERT: Retrain Recommended"
            retrain_recommended = True
        elif wr_20 < 55.0 and total_samples >= 20:
            status = "MILD DRIFT: Monitor Volatility Regime"
            retrain_recommended = False
        else:
            status = "OPTIMAL ALIGNMENT"
            retrain_recommended = False

        return {
            "model_exists": model_exists,
            "model_size_kb": model_size_kb,
            "baseline_accuracy": BASELINE_ACCURACY,
            "rolling_win_rate_20": wr_20,
            "rolling_win_rate_50": wr_50,
            "drift_pct": drift_pct,
            "total_samples": total_samples,
            "status": status,
            "retrain_recommended": retrain_recommended
        }
    except Exception as e:
        return {
            "model_exists": model_exists,
            "model_size_kb": model_size_kb,
            "baseline_accuracy": BASELINE_ACCURACY,
            "rolling_win_rate_20": 0.0,
            "rolling_win_rate_50": 0.0,
            "drift_pct": 0.0,
            "total_samples": 0,
            "status": f"Drift check error: {e}",
            "retrain_recommended": False
        }


def trigger_onnx_retrain(workspace_dir: str) -> Dict[str, Any]:
    """
    Runs train_onnx.py in the workspace using the active Python interpreter.
    """
    script_path = os.path.join(workspace_dir, "train_onnx.py")
    if not os.path.exists(script_path):
        return {"success": False, "error": "train_onnx.py not found"}

    venv_py = os.path.join(workspace_dir, ".venv", "bin", "python3")
    py_exe = venv_py if os.path.exists(venv_py) else sys.executable

    try:
        proc = subprocess.run(
            [py_exe, script_path],
            cwd=workspace_dir,
            capture_output=True,
            text=True,
            timeout=90
        )
        return {
            "success": proc.returncode == 0,
            "returncode": proc.returncode,
            "output_tail": "\n".join(proc.stdout.splitlines()[-12:]),
            "error_tail": "\n".join(proc.stderr.splitlines()[-5:]) if proc.stderr else ""
        }
    except Exception as e:
        return {"success": False, "error": str(e)}

