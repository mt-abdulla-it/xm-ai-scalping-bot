#!/usr/bin/env python3
"""
AegisQuant AI — One-Click Full Target Passive Security Audit Pipeline
Runs DNS, crt.sh Subdomains, SSL/TLS, HTTP Security Headers, Cookie/CORS,
WAF/CDN Fingerprinting, and SPF/DMARC Email-Spoofing checks concurrently.
"""

import re
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Any, List
from ai_engine.osint_cti import query_dns_intelligence, query_crtsh_subdomains, grade_security_headers
from ai_engine.cookie_cors_auditor import audit_url_or_raw_headers
from ai_engine.recon_pro import inspect_ssl_certificate, fingerprint_waf_cdn
from ai_engine.bounty_toolkit import audit_email_spoofing


def run_full_target_audit(target: str) -> Dict[str, Any]:
    """
    Executes all passive security checks in parallel and returns a unified
    Target Risk Scorecard with severity counts and overall A-F grade.
    """
    clean_url = target.strip()
    if not clean_url:
        return {"error": "Empty target"}
    if not clean_url.startswith(("http://", "https://")):
        clean_url = "https://" + clean_url
    domain = re.sub(r"^https?://", "", clean_url).split("/")[0].split(":")[0].lower()

    with ThreadPoolExecutor(max_workers=6) as pool:
        f_dns = pool.submit(query_dns_intelligence, domain)
        f_subs = pool.submit(query_crtsh_subdomains, domain, 25)
        f_hdrs = pool.submit(grade_security_headers, clean_url)
        f_cc = pool.submit(audit_url_or_raw_headers, clean_url)
        f_ssl = pool.submit(inspect_ssl_certificate, domain)
        f_waf = pool.submit(fingerprint_waf_cdn, clean_url)
        f_mail = pool.submit(audit_email_spoofing, domain)

        dns_res = f_dns.result()
        subs_res = f_subs.result()
        hdrs_res = f_hdrs.result()
        cc_res = f_cc.result()
        ssl_res = f_ssl.result()
        waf_res = f_waf.result()
        mail_res = f_mail.result()

    findings: List[Dict[str, str]] = []

    # Collect Cookie/CORS findings
    for f in cc_res.get("findings", []):
        findings.append(f)

    # Collect Email Spoofing findings
    for mf in mail_res.get("findings", []):
        sev = "HIGH" if mf.startswith("HIGH") else "MEDIUM"
        findings.append({
            "severity": sev,
            "cwe": "CWE-290",
            "title": "Email Spoofing / DNS Policy Weakness",
            "detail": mf
        })

    # Collect Missing Security Header findings
    missing_hdrs = hdrs_res.get("missing", [])
    if missing_hdrs and not hdrs_res.get("error"):
        findings.append({
            "severity": "MEDIUM" if "strict-transport-security" in missing_hdrs else "LOW",
            "cwe": "CWE-693",
            "title": f"Missing Security Headers ({len(missing_hdrs)})",
            "detail": "Missing: " + ", ".join(missing_hdrs)
        })

    # SSL expiry check
    days_left = ssl_res.get("days_remaining")
    if isinstance(days_left, int) and days_left < 14:
        findings.append({
            "severity": "HIGH" if days_left <= 0 else "MEDIUM",
            "cwe": "CWE-295",
            "title": "SSL/TLS Certificate Expiring Soon",
            "detail": f"Certificate expires in {days_left} days ({ssl_res.get('expires')})."
        })

    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in findings:
        sev = f.get("severity", "LOW").upper()
        if sev in counts:
            counts[sev] += 1

    overall_grade = hdrs_res.get("grade", "N/A")
    if overall_grade in ("A", "B") and counts["HIGH"] > 0:
        overall_grade = "C"

    return {
        "target": clean_url,
        "domain": domain,
        "overall_grade": overall_grade,
        "severity_counts": counts,
        "total_findings": len(findings),
        "findings": findings,
        "dns": dns_res,
        "subdomains_count": subs_res.get("count", 0),
        "subdomains": subs_res.get("subdomains", []),
        "ssl": ssl_res,
        "headers": hdrs_res,
        "waf_cdn": waf_res,
        "email_spoofing": mail_res
    }
