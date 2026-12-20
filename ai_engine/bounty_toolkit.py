#!/usr/bin/env python3
"""
AegisQuant AI — Bug Bounty Security Toolkit
Provides:
1. HTTP Response Diff & Broken-Access-Control Comparator
2. JavaScript Bundle Endpoint & Secret Extractor
3. SPF / DMARC / MX Email-Spoofing DNS Auditor
4. CVSS v3.1 Base Score Calculator
"""

import re
import math
import json
import difflib
import subprocess
import urllib.request
from typing import Dict, Any, List


def diff_http_responses(resp_a: str, resp_b: str) -> Dict[str, Any]:
    """
    Compares two HTTP responses (e.g. Privileged vs Unprivileged) to surface
    status deltas, size deltas, and line differences.
    """
    a_lines = (resp_a or "").splitlines()
    b_lines = (resp_b or "").splitlines()

    status_a = a_lines[0].strip() if a_lines else "N/A"
    status_b = b_lines[0].strip() if b_lines else "N/A"
    len_a = len(resp_a or "")
    len_b = len(resp_b or "")

    diff_lines = list(difflib.unified_diff(a_lines, b_lines, fromfile="Response_A", tofile="Response_B", lineterm=""))
    similarity = round(difflib.SequenceMatcher(None, resp_a or "", resp_b or "").ratio() * 100.0, 1)

    return {
        "status_a": status_a,
        "status_b": status_b,
        "length_a": len_a,
        "length_b": len_b,
        "length_delta": len_b - len_a,
        "similarity_pct": similarity,
        "bac_hint": "POTENTIAL ACCESS CONTROL / DATA EXPOSURE (High Similarity)" if similarity >= 85.0 and len_b > 50 else "RESPONSES DIFFER",
        "diff_preview": "\n".join(diff_lines[:60])
    }


def extract_js_intel(js_input: str) -> Dict[str, Any]:
    """
    Extracts API routes, GraphQL operations, cloud URLs, and secret patterns
    from JavaScript source text or a fetched .js URL.
    """
    content = (js_input or "").strip()
    source_label = "inline_js"

    if "\n" not in content and content.startswith(("http://", "https://")):
        source_label = content
        req = urllib.request.Request(content, headers={"User-Agent": "AegisQuant-JSAudit/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=6) as resp:
                content = resp.read().decode("utf-8", errors="ignore")
        except Exception as e:
            return {"source": source_label, "error": str(e), "endpoints": [], "cloud_urls": [], "secrets": []}

    endpoints = sorted(set(re.findall(r"""['"`](/(?:api|v[1-9]|auth|admin|user|graphql|internal)[A-Za-z0-9_./:-]{1,80})['"`]""", content)))
    cloud_urls = sorted(set(re.findall(r"https?://[A-Za-z0-9.-]*(?:s3\.amazonaws\.com|storage\.googleapis\.com|blob\.core\.windows\.net)[A-Za-z0-9_./-]*", content)))
    gql_ops = sorted(set(re.findall(r"\b(?:query|mutation)\s+([A-Za-z0-9_]{2,40})", content)))

    secret_hits = []
    for label, rx in [
        ("AWS Key", r"\bAKIA[0-9A-Z]{16}\b"),
        ("Google API Key", r"\bAIza[0-9A-Za-z_-]{35}\b"),
        ("Bearer/JWT", r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")
    ]:
        for m in set(re.findall(rx, content)):
            secret_hits.append({"type": label, "masked": m[:6] + "..." + m[-4:]})

    return {
        "source": source_label,
        "endpoint_count": len(endpoints),
        "endpoints": endpoints[:40],
        "graphql_operations": gql_ops[:20],
        "cloud_urls": cloud_urls[:20],
        "secrets": secret_hits[:15]
    }


def _dig_txt(name: str, qtype: str = "TXT") -> List[str]:
    try:
        out = subprocess.check_output(["dig", "+short", qtype, name], text=True, timeout=4)
        return [line.strip().strip('"') for line in out.splitlines() if line.strip()]
    except Exception:
        return []


def audit_email_spoofing(domain: str) -> Dict[str, Any]:
    """
    Audits MX, SPF, and DMARC records on a domain for email-spoofing resilience.
    """
    clean_dom = re.sub(r"^https?://", "", domain.strip()).split("/")[0].lower()
    if not clean_dom or "." not in clean_dom:
        return {"domain": clean_dom, "error": "Invalid domain"}

    mx_recs = _dig_txt(clean_dom, "MX")
    txt_recs = _dig_txt(clean_dom, "TXT")
    dmarc_recs = _dig_txt(f"_dmarc.{clean_dom}", "TXT")

    spf = [r for r in txt_recs if r.lower().startswith("v=spf1")]
    dmarc = [r for r in dmarc_recs if r.lower().startswith("v=dmarc1")]

    findings: List[str] = []
    if not spf:
        findings.append("HIGH: Missing SPF record (v=spf1).")
    elif "~all" in spf[0] or "?all" in spf[0]:
        findings.append("MEDIUM: SPF uses softfail (~all) or neutral (?all) instead of strict (-all).")

    if not dmarc:
        findings.append("HIGH: Missing DMARC record (_dmarc).")
    elif "p=none" in dmarc[0].lower():
        findings.append("MEDIUM: DMARC policy is set to monitoring only (p=none) — spoofing not blocked.")

    return {
        "domain": clean_dom,
        "mx_records": mx_recs,
        "spf": spf,
        "dmarc": dmarc,
        "spoof_risk": "HIGH" if any("HIGH" in f for f in findings) else ("MEDIUM" if findings else "LOW / PROTECTED"),
        "findings": findings
    }


def calculate_cvss31(metrics: Dict[str, str]) -> Dict[str, Any]:
    """
    Computes CVSS v3.1 Base Score from standard metric codes.
    """
    av_w = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.20}
    ac_w = {"L": 0.77, "H": 0.44}
    ui_w = {"N": 0.85, "R": 0.62}
    cia_w = {"N": 0.0, "L": 0.22, "H": 0.56}

    av = metrics.get("AV", "N").upper()
    ac = metrics.get("AC", "L").upper()
    pr = metrics.get("PR", "N").upper()
    ui = metrics.get("UI", "N").upper()
    s = metrics.get("S", "U").upper()
    c = metrics.get("C", "H").upper()
    i = metrics.get("I", "N").upper()
    a = metrics.get("A", "N").upper()

    pr_w = ({"N": 0.85, "L": 0.68, "H": 0.50} if s == "C" else {"N": 0.85, "L": 0.62, "H": 0.27})

    iss = 1.0 - ((1.0 - cia_w.get(c, 0.0)) * (1.0 - cia_w.get(i, 0.0)) * (1.0 - cia_w.get(a, 0.0)))
    if s == "U":
        impact = 6.42 * iss
    else:
        impact = 7.52 * (iss - 0.029) - 3.25 * ((iss - 0.02) ** 15)

    exploitability = 8.22 * av_w.get(av, 0.85) * ac_w.get(ac, 0.77) * pr_w.get(pr, 0.85) * ui_w.get(ui, 0.85)

    if impact <= 0:
        score = 0.0
    else:
        raw = (impact + exploitability) if s == "U" else 1.08 * (impact + exploitability)
        score = math.ceil(min(raw, 10.0) * 10.0) / 10.0

    if score == 0.0:
        sev = "NONE"
    elif score < 4.0:
        sev = "LOW"
    elif score < 7.0:
        sev = "MEDIUM"
    elif score < 9.0:
        sev = "HIGH"
    else:
        sev = "CRITICAL"

    vector = f"CVSS:3.1/AV:{av}/AC:{ac}/PR:{pr}/UI:{ui}/S:{s}/C:{c}/I:{i}/A:{a}"
    return {"score": score, "severity": sev, "vector": vector}

