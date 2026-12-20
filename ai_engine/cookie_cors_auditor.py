#!/usr/bin/env python3
"""
AegisQuant AI — Session Cookie & CORS Misconfiguration Auditor
Audits captured HTTP responses or live URL headers for insecure cookie attributes
(HttpOnly, Secure, SameSite) and risky CORS configurations.
"""

import re
import urllib.request
from typing import Dict, Any, List


def audit_cookie_and_cors_headers(headers_list: List[str], target_url: str = "") -> Dict[str, Any]:
    """
    Audits a list of 'Header-Name: value' strings for cookie & CORS weaknesses.
    """
    findings: List[Dict[str, str]] = []
    acao = ""
    acac = ""
    cookies_checked = 0

    for raw_line in headers_list:
        if ":" not in raw_line:
            continue
        name, val = raw_line.split(":", 1)
        lname = name.strip().lower()
        val_s = val.strip()

        if lname == "set-cookie":
            cookies_checked += 1
            cookie_name = val_s.split("=", 1)[0].strip()
            lval = val_s.lower()
            missing_flags = []
            if "httponly" not in lval:
                missing_flags.append("HttpOnly (CWE-1004)")
            if "secure" not in lval:
                missing_flags.append("Secure (CWE-614)")
            if "samesite" not in lval:
                missing_flags.append("SameSite (CWE-352)")
            if missing_flags:
                findings.append({
                    "severity": "MEDIUM" if "Secure" in str(missing_flags) else "LOW",
                    "cwe": "CWE-614 / CWE-1004",
                    "title": f"Insecure Cookie Flags on '{cookie_name}'",
                    "detail": f"Cookie '{cookie_name}' is missing: {', '.join(missing_flags)}."
                })
        elif lname == "access-control-allow-origin":
            acao = val_s
        elif lname == "access-control-allow-credentials":
            acac = val_s.lower()

    if acao == "*" and acac == "true":
        findings.append({
            "severity": "HIGH",
            "cwe": "CWE-942",
            "title": "Wildcard CORS with Credentials Enabled",
            "detail": "Access-Control-Allow-Origin: * combined with Allow-Credentials: true."
        })
    elif acao.lower() == "null":
        findings.append({
            "severity": "MEDIUM",
            "cwe": "CWE-942",
            "title": "CORS Allows 'null' Origin",
            "detail": "Access-Control-Allow-Origin: null can be abused from sandboxed iframes."
        })
    elif acao == "https://untrusted-audit.example":
        findings.append({
            "severity": "HIGH" if acac == "true" else "MEDIUM",
            "cwe": "CWE-942",
            "title": "Arbitrary Origin Reflected in CORS Header",
            "detail": f"Server reflected untrusted Origin ({acao}) with Allow-Credentials={acac or 'false'}."
        })

    return {
        "target": target_url or "captured_headers",
        "cookies_audited": cookies_checked,
        "acao": acao or None,
        "acac": acac or None,
        "findings": findings
    }


def audit_url_or_raw_headers(target_or_raw: str) -> Dict[str, Any]:
    """
    Accepts either a URL (fetches headers with an Origin probe) or raw HTTP response headers.
    """
    text = (target_or_raw or "").strip()
    if not text:
        return {"target": "", "cookies_audited": 0, "findings": []}

    if "\n" not in text and ("." in text or text.startswith(("http://", "https://"))):
        url = text if text.startswith(("http://", "https://")) else "https://" + text
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "AegisQuant-HeaderAuditor/1.0",
                "Origin": "https://untrusted-audit.example"
            },
            method="HEAD"
        )
        try:
            with urllib.request.urlopen(req, timeout=6) as resp:
                hdr_lines = [f"{k}: {v}" for k, v in resp.headers.items()]
                return audit_cookie_and_cors_headers(hdr_lines, target_url=url)
        except Exception as e:
            return {"target": url, "cookies_audited": 0, "findings": [], "error": str(e)}

    return audit_cookie_and_cors_headers(text.splitlines())

