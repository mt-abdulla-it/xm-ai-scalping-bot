#!/usr/bin/env python3
"""
AegisQuant AI — Bug Bounty Findings Vault & Program Tracker (SQLite)
Persists discovered security findings per program with lifecycle status tracking.
"""

import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, Any, List
from ai_engine.database import DB_PATH


def _init_vault_table(db_path: str = DB_PATH) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bounty_vault (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                program TEXT NOT NULL,
                title TEXT NOT NULL,
                severity TEXT NOT NULL,
                cvss_score REAL DEFAULT 0.0,
                status TEXT NOT NULL DEFAULT 'Draft',
                target TEXT DEFAULT '',
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def add_vault_finding(
    program: str,
    title: str,
    severity: str = "MEDIUM",
    cvss_score: float = 5.3,
    status: str = "Draft",
    target: str = "",
    notes: str = "",
    db_path: str = DB_PATH
) -> int:
    _init_vault_table(db_path)
    now_str = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO bounty_vault (program, title, severity, cvss_score, status, target, notes, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (program.strip() or "General", title.strip(), severity.upper(), float(cvss_score), status, target.strip(), notes.strip(), now_str)
        )
        conn.commit()
        return int(cur.lastrowid)


def list_vault_findings(db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    _init_vault_table(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM bounty_vault ORDER BY id DESC LIMIT 100").fetchall()
        return [dict(r) for r in rows]


def update_vault_status(finding_id: int, status: str, db_path: str = DB_PATH) -> bool:
    _init_vault_table(db_path)
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute("UPDATE bounty_vault SET status = ? WHERE id = ?", (status, finding_id))
        conn.commit()
        return cur.rowcount > 0


def delete_vault_finding(finding_id: int, db_path: str = DB_PATH) -> bool:
    _init_vault_table(db_path)
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute("DELETE FROM bounty_vault WHERE id = ?", (finding_id,))
        conn.commit()
        return cur.rowcount > 0

