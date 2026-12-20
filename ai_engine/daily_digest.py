#!/usr/bin/env python3
"""
AegisQuant AI — Daily Quant Digest Builder & Telegram Dispatcher
Compiles live balance, equity, win rate, symbol attribution, and execution grade
into a concise daily briefing.
"""

from datetime import datetime, timezone
from typing import Dict, Any
from ai_engine.portfolio_attribution import compute_symbol_attribution
from ai_engine.execution_auditor import audit_broker_execution
from ai_engine.trading_journal import calculate_hwm_metrics
from ai_engine.telegram_notifier import send_telegram_alert


def build_daily_digest(
    trading_data: Dict[str, Any],
    files_dir: str,
    term_logs_dir: str
) -> Dict[str, Any]:
    """
    Builds a formatted daily performance briefing from live telemetry and CSV logs.
    """
    import os
    ml_csv = os.path.join(files_dir, "XMBot_ML_Data.csv")
    trade_csv = os.path.join(files_dir, "trade_log.csv")

    balance = float(trading_data.get("balance", 0.0))
    equity = float(trading_data.get("equity", 0.0))
    today_pnl = float(trading_data.get("today_pnl", 0.0))
    win_rate = float(trading_data.get("win_rate", 0.0))

    attr = compute_symbol_attribution(trade_csv)
    exec_audit = audit_broker_execution(term_logs_dir, trade_csv)
    hwm = calculate_hwm_metrics(ml_csv, current_balance=balance)

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    sign = "+" if today_pnl >= 0 else ""

    text = (
        f"📊 AegisQuant Daily Quant Digest ({date_str})\n"
        f"• Balance: ${balance:.2f} | Equity: ${equity:.2f}\n"
        f"• Session P&L: {sign}${today_pnl:.2f} | Win Rate: {win_rate:.1f}%\n"
        f"• HWM Status: {hwm.get('watermark_status', 'N/A')}\n"
        f"• Best Pair: {attr.get('best_symbol') or 'N/A'} | Worst: {attr.get('worst_symbol') or 'N/A'}\n"
        f"• Broker Execution: Grade {exec_audit.get('execution_grade')} ({exec_audit.get('avg_latency_ms')} ms avg)"
    )

    return {
        "date": date_str,
        "summary_text": text,
        "balance": balance,
        "equity": equity,
        "today_pnl": today_pnl,
        "best_symbol": attr.get("best_symbol"),
        "execution_grade": exec_audit.get("execution_grade")
    }


def dispatch_daily_digest_telegram(digest: Dict[str, Any]) -> Dict[str, Any]:
    return send_telegram_alert(digest.get("summary_text", ""))

