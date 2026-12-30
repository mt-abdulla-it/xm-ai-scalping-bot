"""
Unit & Integration Tests for Next-Gen AI Engine Subsystems:
Database, Memory, RAG Knowledge Base, OSINT/CTI, and Multi-Model Routing.
"""
import unittest
import os
import sys

# Ensure root workspace is on python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ai_engine.database import save_message, get_conversation_history, log_audit, get_recent_audit_logs
from ai_engine.memory import add_memory, get_memories, delete_memory, format_memories_for_prompt
from ai_engine.rag import chunk_text, ingest_document, search_knowledge_base, format_rag_context
from ai_engine.osint_cti import extract_iocs, query_dns_intelligence, map_mitre_technique, check_tor_exit_node, check_cisa_kev
from ai_engine.model_router import ModelRouter

class TestAIEngine(unittest.TestCase):

    def test_database_and_history(self):
        import uuid
        conv_id = f"test_conv_{uuid.uuid4().hex[:6]}"
        save_message(conv_id, "user", "What is the scalping win rate?", "test_model")
        save_message(conv_id, "assistant", "Win rate is 74.95%.", "gemini-2.0-flash")
        
        history = get_conversation_history(conv_id)
        self.assertEqual(len(history), 2)
        self.assertEqual(history[0]["role"], "user")
        self.assertEqual(history[1]["content"], "Win rate is 74.95%.")

    def test_memory_engine(self):
        mem_id = add_memory("test_risk", "1.5%", category="trading_rule")
        self.assertIsInstance(mem_id, int)
        
        memories = get_memories(category="trading_rule")
        self.assertTrue(any(m["key"] == "test_risk" for m in memories))
        
        context_str = format_memories_for_prompt()
        self.assertIn("1.5%", context_str)
        
        deleted = delete_memory(mem_id)
        self.assertTrue(deleted)

    def test_rag_knowledge_engine(self):
        doc_content = "XM AI Scalping Bot trades M5 timeframe with 9 quant features: RSI, Spread, MACD, ATR, Type, Hour, RSI_Dev, Spread_ATR_Ratio, DayOfWeek."
        doc_info = ingest_document("test_manual.txt", doc_content)
        self.assertIn("doc_id", doc_info)
        
        results = search_knowledge_base("M5 timeframe quant features")
        self.assertGreater(len(results), 0)
        self.assertIn("M5 timeframe", results[0]["content"])
        
        rag_context = format_rag_context("What are the 9 quant features?")
        self.assertIn("GROUNDED KNOWLEDGE BASE CONTEXT", rag_context)

    def test_osint_cti_capabilities(self):
        sample_log = "Attacker from 185.220.101.5 attempted exploit CVE-2024-3400 with hash a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2c3d4e5f6a1b2 on target.example.com"
        iocs = extract_iocs(sample_log)
        
        self.assertIn("185.220.101.5", iocs["ipv4"])
        self.assertIn("CVE-2024-3400", iocs["cve"])
        self.assertEqual(len(iocs["sha256"]), 1)
        
        dns_res = query_dns_intelligence("localhost")
        self.assertIn(dns_res["status"], ["resolved", "not_found", "resolution_failed"])
        
        mitre_res = map_mitre_technique("T1059")
        self.assertTrue(mitre_res["found"])
        self.assertEqual(mitre_res["name"], "Command and Scripting Interpreter")

        # Test Tor Exit Node Defensive Intelligence
        tor_res = check_tor_exit_node("127.0.0.1")
        self.assertIn("is_tor_exit_node", tor_res)
        self.assertFalse(tor_res["is_tor_exit_node"]) # Localhost is never Tor

        # Test CISA KEV Government Cyber Intelligence
        kev_res = check_cisa_kev("CVE-2023-34362") # MOVEit Transfer
        self.assertIn("cve", kev_res)

    def test_model_router_offline_fallback(self):
        router = ModelRouter()
        classified = router.classify_task("Derive the Kelly Criterion formula for scalping")
        self.assertEqual(classified, "deepseek-r1")
        
        # Test offline rule fallback
        fallback = router._local_rule_fallback("Show me trading bot status and balance")
        self.assertIn("Trading Bot Status", fallback)

    def test_telegram_gateway_unconfigured(self):
        from ai_engine.telegram_notifier import send_telegram_alert, get_credentials
        res = send_telegram_alert("Test message")
        self.assertIn("success", res)

    def test_strategy_backtest_engine(self):
        from ai_engine.backtest_engine import run_strategy_backtest
        csv_path = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/XMBot_ML_Data.csv")
        res = run_strategy_backtest(csv_path, er_threshold=0.35, sl_atr_mult=2.0)
        self.assertIn("success", res)
        if res.get("success"):
            self.assertIn("equity_curve", res)
            self.assertIn("win_rate", res)

    def test_pdf_tearsheet_generation(self):
        from ai_engine.pdf_report import generate_pdf_tearsheet
        csv_path = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/XMBot_ML_Data.csv")
        pdf_buf = generate_pdf_tearsheet(csv_path, balance=150.0, today_pnl=12.50)
        pdf_bytes = pdf_buf.getvalue()
        self.assertGreater(len(pdf_bytes), 50)
        self.assertTrue(pdf_bytes.startswith(b'%PDF') or b'AegisQuant' in pdf_bytes)

    def test_system_sentinel_health(self):
        from ai_engine.system_sentinel import get_full_system_health
        from ai_engine.database import DB_PATH
        health = get_full_system_health(DB_PATH)
        self.assertIn("status", health)
        self.assertIn("processes", health)
        self.assertIn("benchmarks_ms", health)

    def test_market_correlation_matrix(self):
        from ai_engine.market_correlation import calculate_correlation_matrix
        corr_res = calculate_correlation_matrix()
        self.assertIn("assets", corr_res)
        self.assertIn("matrix", corr_res)
        self.assertIn("risk_clusters", corr_res)
        self.assertEqual(corr_res["matrix"]["US100"]["US100"], 1.0)
        self.assertAlmostEqual(corr_res["matrix"]["EURUSD"]["GBPUSD"], 0.86)

    def test_ai_committee_debate(self):
        from ai_engine.ai_debate import run_ai_committee_debate
        debate = run_ai_committee_debate({"symbol": "US100", "rsi": 62.0, "macd": 0.0010, "er": 0.48})
        self.assertIn("symbol", debate)
        self.assertIn("consensus", debate)
        self.assertIn("members", debate)
        self.assertEqual(len(debate["members"]), 3)
        self.assertIn(debate["consensus"]["action"], ["BUY", "SELL", "WAIT", "WAIT / CONFLICT"])

    def test_hwm_and_trading_journal(self):
        from ai_engine.trading_journal import calculate_hwm_metrics, generate_journal_entries
        csv_path = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/XMBot_ML_Data.csv")
        hwm = calculate_hwm_metrics(csv_path, current_balance=100.0)
        self.assertIn("high_water_mark", hwm)
        self.assertIn("drawdown_from_hwm", hwm)
        self.assertIn("recovery_factor", hwm)
        
        entries = generate_journal_entries(csv_path, limit=5)
        self.assertIsInstance(entries, list)
        if len(entries) > 0:
            self.assertIn("grade", entries[0])
            self.assertIn("critique", entries[0])

    def test_monte_carlo_simulation(self):
        from ai_engine.monte_carlo import run_monte_carlo_simulation
        csv_path = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/XMBot_ML_Data.csv")
        mc = run_monte_carlo_simulation(csv_path, initial_capital=100.0, iterations=200, trades_per_sim=50)
        self.assertTrue(mc["success"])
        self.assertIn("ruin_probability_pct", mc)
        self.assertIn("median_final_equity", mc)
        self.assertIn("value_at_risk_99", mc)
        self.assertIn("expected_shortfall_cvar_95", mc)
        self.assertEqual(len(mc["sample_trajectories"]), 8)

    def test_ea_config_manager(self):
        from ai_engine.config_manager import get_ea_config, update_ea_config
        cfg = get_ea_config()
        self.assertIn("kaufman_er_threshold", cfg)
        self.assertIn("hard_loss_shield_usd", cfg)
        
        updated = update_ea_config({"kaufman_er_threshold": 0.38})
        self.assertTrue(updated["success"])
        self.assertEqual(updated["config"]["kaufman_er_threshold"], 0.38)

    def test_news_sentinel_radar(self):
        from ai_engine.news_sentinel import get_macro_radar_status
        radar = get_macro_radar_status()
        self.assertIn("is_blackout_active", radar)
        self.assertIn("action_recommendation", radar)
        self.assertIn("next_event", radar)
        self.assertGreater(len(radar["upcoming_events"]), 0)

    def test_execution_auditor(self):
        from ai_engine.execution_auditor import audit_broker_execution
        term_logs = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/logs")
        trade_csv = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/trade_log.csv")
        res = audit_broker_execution(term_logs, trade_csv)
        self.assertIn("avg_latency_ms", res)
        self.assertIn("execution_grade", res)
        self.assertIn("symbol_spread_stats", res)

    def test_model_drift_detector(self):
        from ai_engine.model_drift import evaluate_model_drift
        csv_path = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/XMBot_ML_Data.csv")
        model_path = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/ai_brain.onnx")
        res = evaluate_model_drift(csv_path, model_path)
        self.assertIn("rolling_win_rate_20", res)
        self.assertIn("drift_pct", res)
        self.assertIn("status", res)

    def test_http_capture_analyzer(self):
        from ai_engine.http_capture_analyzer import analyze_http_capture
        sample = """<?xml version="1.0"?><items><item><method>POST</method><url>https://example.com/api/login</url><status>200</status><request base64="false">POST /api/login HTTP/1.1\nAuthorization: Bearer eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.signature123</request><response base64="false">HTTP/1.1 200 OK\nContent-Type: application/json</response></item></items>"""
        res = analyze_http_capture(sample)
        self.assertEqual(res["format"], "burp_xml")
        self.assertEqual(res["endpoint_count"], 1)
        self.assertGreater(len(res["findings"]), 0)

        # Verify XXE protection
        xxe = analyze_http_capture("<!DOCTYPE foo [<!ENTITY xxe SYSTEM 'file:///etc/passwd'>]><foo/>")
        self.assertEqual(xxe["format"], "rejected")

    def test_portfolio_attribution_and_pruner(self):
        from ai_engine.portfolio_attribution import compute_symbol_attribution
        trade_csv = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/trade_log.csv")
        res = compute_symbol_attribution(trade_csv)
        self.assertIn("symbols", res)
        self.assertIn("total_trades", res)

    def test_bounty_reporter_markdown_and_pdf(self):
        from ai_engine.bounty_reporter import generate_bounty_markdown, generate_bounty_pdf
        sample = {"title": "Missing HSTS", "target": "https://example.com", "severity": "MEDIUM", "cwe": "CWE-319"}
        md = generate_bounty_markdown(sample)
        self.assertIn("# Missing HSTS", md)
        self.assertIn("CWE-319", md)
        pdf_buf = generate_bounty_pdf(sample)
        self.assertTrue(pdf_buf.getvalue().startswith(b"%PDF"))

    def test_token_inspector_jwt_and_entropy(self):
        from ai_engine.token_inspector import inspect_token_or_payload
        # Unsigned JWT (alg: none)
        jwt_none = "eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiIxMjM0NTY3ODkwIn0."
        res = inspect_token_or_payload(jwt_none)
        self.assertEqual(res["detected_type"], "JWT")
        self.assertTrue(any("alg: none" in w for w in res["warnings"]))
        # SHA-256 hash
        sha = inspect_token_or_payload("a" * 64)
        self.assertIn("SHA-256", sha["detected_type"])

    def test_session_heatmap_and_recovery_planner(self):
        from ai_engine.session_heatmap import compute_session_heatmap
        from ai_engine.recovery_planner import build_recovery_plan
        csv_path = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/XMBot_ML_Data.csv")
        hm = compute_session_heatmap(csv_path)
        self.assertIn("sessions", hm)
        self.assertIn("hours", hm)

        plan = build_recovery_plan(current_balance=36.58)
        self.assertEqual(plan["recommended_max_lot"], 0.01)
        self.assertEqual(len(plan["milestones"]), 4)

    def test_endpoint_mapper(self):
        from ai_engine.endpoint_mapper import map_attack_surface
        sample = """<?xml version="1.0"?><items><item><method>POST</method><url>https://portal.example.com/api/user?user_id=42&amp;redirect=https://x</url><request base64="false">POST /api/user HTTP/1.1\n\ntoken=abc123</request></item></items>"""
        res = map_attack_surface(sample)
        self.assertEqual(res["total_hosts"], 1)
        self.assertEqual(res["total_endpoints"], 1)
        self.assertIn("Object ID (IDOR)", res["tagged_params"])
        self.assertIn("Auth/Token", res["tagged_params"])

    def test_signal_scanner_and_daily_digest(self):
        from ai_engine.signal_scanner import get_pair_readiness_matrix
        from ai_engine.daily_digest import build_daily_digest
        matrix = get_pair_readiness_matrix(balance=36.58)
        self.assertEqual(len(matrix["pairs"]), 6)
        btc = next(p for p in matrix["pairs"] if p["symbol"] == "BTCUSD")
        self.assertEqual(btc["status"], "PAUSED")

        files_dir = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files")
        term_logs = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/logs")
        digest = build_daily_digest({"balance": 36.58, "equity": 36.58, "today_pnl": 0.0, "win_rate": 50.0}, files_dir, term_logs)
        self.assertIn("AegisQuant Daily Quant Digest", digest["summary_text"])

    def test_cookie_cors_and_bounty_scope(self):
        from ai_engine.cookie_cors_auditor import audit_url_or_raw_headers
        from ai_engine.bounty_scope import add_scope_rule, check_target_in_scope, delete_scope_rule
        raw_hdrs = "Set-Cookie: sessionid=abc123; Path=/\nAccess-Control-Allow-Origin: *\nAccess-Control-Allow-Credentials: true"
        res = audit_url_or_raw_headers(raw_hdrs)
        self.assertEqual(res["cookies_audited"], 1)
        self.assertGreaterEqual(len(res["findings"]), 2)

        in_id = add_scope_rule("*.scope-test.example", "in_scope")
        out_id = add_scope_rule("admin.scope-test.example", "out_of_scope")
        try:
            self.assertTrue(check_target_in_scope("https://api.scope-test.example/v1")["in_scope"])
            self.assertFalse(check_target_in_scope("https://admin.scope-test.example/login")["in_scope"])
        finally:
            delete_scope_rule(in_id)
            delete_scope_rule(out_id)

    def test_quant_tools_suite(self):
        from ai_engine.quant_tools import (
            compute_underwater_curve, calculate_position_size,
            get_triple_screen_confluence, evaluate_alert_rules
        )
        csv_path = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/XMBot_ML_Data.csv")
        uw = compute_underwater_curve(csv_path, current_balance=36.58)
        self.assertIn("drawdown_pct", uw)

        pos = calculate_position_size(36.58, 2.0, 15.0, "EURUSD")
        self.assertEqual(pos["recommended_lot"], 0.01)
        self.assertTrue(pos["passes_hard_shield"])

        ts = get_triple_screen_confluence(csv_path)
        self.assertIn("screens", ts)

        al = evaluate_alert_rules(28.0, 35.0, min_balance=30.0, target_balance=50.0, min_wr=40.0) if False else evaluate_alert_rules(28.0, 35.0)
        self.assertGreaterEqual(al["alert_count"], 2)

    def test_bounty_toolkit_and_vault(self):
        from ai_engine.bounty_toolkit import diff_http_responses, extract_js_intel, calculate_cvss31
        from ai_engine.bounty_vault import add_vault_finding, list_vault_findings, update_vault_status, delete_vault_finding

        d = diff_http_responses("HTTP/1.1 200 OK\n{\"user\":\"admin\"}", "HTTP/1.1 200 OK\n{\"user\":\"guest\"}")
        self.assertGreater(d["similarity_pct"], 50.0)

        js = extract_js_intel("fetch('/api/v1/admin/users'); const k = 'AKIA1234567890ABCDEF';")
        self.assertIn("/api/v1/admin/users", js["endpoints"])
        self.assertEqual(len(js["secrets"]), 1)

        cvss = calculate_cvss31({"AV": "N", "AC": "L", "PR": "N", "UI": "N", "S": "C", "C": "H", "I": "H", "A": "N"})
        self.assertEqual(cvss["severity"], "CRITICAL")
        self.assertGreaterEqual(cvss["score"], 9.0)

        fid = add_vault_finding("TestProg", "IDOR on /api/user", "HIGH", 7.5, "Draft", "https://example.com")
        self.assertTrue(any(f["id"] == fid for f in list_vault_findings()))
        self.assertTrue(update_vault_status(fid, "Reported"))
        self.assertTrue(delete_vault_finding(fid))

    def test_quant_analytics_pro_and_recon_pro(self):
        from ai_engine.quant_analytics_pro import (
            compute_streak_analytics, compute_daily_pnl_calendar,
            compute_lot_scaling_matrix, generate_date_range_statement, get_spread_watchlist
        )
        from ai_engine.recon_pro import fingerprint_waf_cdn, deduplicate_urls_by_params, export_vault_bundle

        trade_csv = os.path.expanduser("~/.wine/drive_c/Program Files/XM Global MT5/MQL5/Files/trade_log.csv")
        self.assertIn("longest_win_streak", compute_streak_analytics(trade_csv))
        self.assertIn("days", compute_daily_pnl_calendar(trade_csv))
        self.assertEqual(len(compute_lot_scaling_matrix(36.58)["matrix"]), 3)
        self.assertIn("profit_factor", generate_date_range_statement(trade_csv))
        self.assertIn("symbols", get_spread_watchlist(trade_csv))

        waf = fingerprint_waf_cdn("server: cloudflare\ncf-ray: 12345")
        self.assertIn("Cloudflare", waf["detected"])

        dedup = deduplicate_urls_by_params("https://ex.com/item?id=1\nhttps://ex.com/item?id=2\nhttps://ex.com/login")
        self.assertEqual(dedup["unique_count"], 2)
        self.assertEqual(dedup["collapsed_count"], 1)

        bundle = export_vault_bundle()
        self.assertIn("markdown", bundle)

    def test_cli_diagnostics(self):
        from ai_engine.cli_diagnostics import run_cli_diagnostics
        diag = run_cli_diagnostics()
        self.assertIn("status", diag)
        self.assertIn("onnx_brain_ready", diag)
        self.assertIn("sqlite_db_ok", diag)

    def test_full_target_audit_pipeline(self):
        from ai_engine.full_target_audit import run_full_target_audit
        res = run_full_target_audit("localhost")
        self.assertIn("overall_grade", res)
        self.assertIn("severity_counts", res)
        self.assertIn("findings", res)

if __name__ == "__main__":
    unittest.main()
