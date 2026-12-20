#!/usr/bin/env python3
"""
AegisQuant AI — Bug Bounty Program Scope Guard (SQLite-Backed)
Stores in-scope and out-of-scope domain/wildcard rules and validates whether
a target URL or subdomain is authorized for testing.
"""

import os
import re
import fnmatch
import sqlite3
import urllib.parse
from datetime import datetime, timezone
from typing import Dict, Any, List
from ai_engine.database import DB_PATH


def _init_scope_table(db_path: str = DB_PATH) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS bounty_scope (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pattern TEXT NOT NULL,
                scope_type TEXT NOT NULL CHECK(scope_type IN ('in_scope', 'out_of_scope')),
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _extract_host(target: str) -> str:
    cleaned = target.strip().lower()
    if "://" in cleaned:
        return (urllib.parse.urlparse(cleaned).hostname or "").lower()
    return cleaned.split("/")[0].split(":")[0]


def add_scope_rule(pattern: str, scope_type: str = "in_scope", db_path: str = DB_PATH) -> int:
    _init_scope_table(db_path)
    clean_pat = _extract_host(pattern)
    if scope_type not in ("in_scope", "out_of_scope"):
        scope_type = "in_scope"
    now_str = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            "INSERT INTO bounty_scope (pattern, scope_type, created_at) VALUES (?, ?, ?)",
            (clean_pat, scope_type, now_str)
        )
        conn.commit()
        return int(cur.lastrowid)


def list_scope_rules(db_path: str = DB_PATH) -> List[Dict[str, Any]]:
    _init_scope_table(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT id, pattern, scope_type, created_at FROM bounty_scope ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def delete_scope_rule(rule_id: int, db_path: str = DB_PATH) -> bool:
    _init_scope_table(db_path)
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute("DELETE FROM bounty_scope WHERE id = ?", (rule_id,))
        conn.commit()
        return cur.rowcount > 0


def check_target_in_scope(target: str, db_path: str = DB_PATH) -> Dict[str, Any]:
    """
    Evaluates a target URL/domain against saved scope rules.
    Out-of-scope rules always take precedence over in-scope rules.
    """
    host = _extract_host(target)
    rules = list_scope_rules(db_path)
    if not rules:
        return {"host": host, "in_scope": None, "status": "NO SCOPE RULES DEFINED"}

    def _matches(pat: str, h: str) -> bool:
        if fnmatch.fnmatch(h, pat):
            return True
        if pat.startswith("*.") and h == pat[2:]:
            return False
        return False

    for r in rules:
        if r["scope_type"] == "out_of_scope" and _matches(r["pattern"], host):
            return {
                "host": host,
                "in_scope": False,
                "matched_rule": r["pattern"],
                "status": "OUT OF SCOPE (DO NOT TEST)"
            }

    for r in rules:
        if r["scope_type"] == "in_scope" and _matches(r["pattern"], host):
            return {
                "host": host,
                "in_scope": True,
                "matched_rule": r["pattern"],
                "status": "IN SCOPE (AUTHORIZED)"
            }

    return {"host": host, "in_scope": False, "matched_rule": None, "status": "NOT IN SCOPE LIST"}

