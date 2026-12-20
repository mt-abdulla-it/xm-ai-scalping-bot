#!/usr/bin/env python3
"""
AegisQuant AI — Small-Account Recovery & Compounding Milestone Planner
Calculates conservative trade-count projections and safe lot caps to grow
a micro account through sequential capital milestones.
"""

from typing import Dict, Any, List


def build_recovery_plan(
    current_balance: float = 36.58,
    max_risk_usd: float = 1.50,
    win_rate_pct: float = 65.0,
    avg_win_usd: float = 0.85,
    avg_loss_usd: float = 1.20
) -> Dict[str, Any]:
    """
    Computes expected value per trade and estimated trades to reach recovery milestones.
    """
    wr = max(0.05, min(0.95, win_rate_pct / 100.0))
    expectancy = round((wr * avg_win_usd) - ((1.0 - wr) * avg_loss_usd), 3)

    if current_balance < 50.0:
        rec_lot = 0.01
        tier = "MICRO PRESERVATION (<$50)"
    elif current_balance < 100.0:
        rec_lot = 0.02
        tier = "RECOVERY PHASE ($50-$100)"
    else:
        rec_lot = 0.03
        tier = "GROWTH PHASE ($100+)"

    targets = [50.0, 75.0, 100.0, 150.0]
    milestones: List[Dict[str, Any]] = []
    for target in targets:
        if current_balance >= target:
            milestones.append({
                "target_usd": target,
                "remaining_usd": 0.0,
                "est_trades": 0,
                "status": "ACHIEVED"
            })
        else:
            needed = round(target - current_balance, 2)
            est_trades = int(round(needed / expectancy)) if expectancy > 0.01 else None
            milestones.append({
                "target_usd": target,
                "remaining_usd": needed,
                "est_trades": est_trades,
                "status": "IN PROGRESS"
            })

    return {
        "current_balance": round(current_balance, 2),
        "tier": tier,
        "recommended_max_lot": rec_lot,
        "hard_loss_shield_usd": round(max_risk_usd, 2),
        "assumed_win_rate_pct": round(win_rate_pct, 1),
        "expectancy_per_trade": expectancy,
        "milestones": milestones
    }

