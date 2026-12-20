#!/usr/bin/env python3
"""
AegisQuant AI — Defensive HTTP & Burp XML Capture Security Analyzer
Performs passive static auditing of HTTP/XML request-response captures to extract
endpoints, parameters, potential secret/token exposure, and OWASP/CWE findings.
"""

import re
import base64
import xml.etree.ElementTree as ET
from typing import Dict, Any, List


SECRET_PATTERNS = [
    ("JWT Token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("Bearer Authorization", re.compile(r"Authorization:\s*Bearer\s+[A-Za-z0-9._-]{12,}", re.IGNORECASE)),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Generic API Key Param", re.compile(r"(?:api[_-]?key|token|secret|password)\s*[=:]\s*['\"]?([A-Za-z0-9_.-]{8,})", re.IGNORECASE)),
]


def _decode_burp_field(elem) -> str:
    if elem is None or not elem.text:
        return ""
    text = elem.text.strip()
    if elem.attrib.get("base64", "false").lower() == "true":
        try:
            return base64.b64decode(text).decode("utf-8", errors="ignore")
        except Exception:
            return text
    return text


def analyze_http_capture(raw_content: str) -> Dict[str, Any]:
    """
    Analyzes a Burp Suite XML export or raw HTTP request/response text
    and returns extracted endpoints, secret exposure alerts, and OWASP/CWE findings.
    """
    endpoints: List[Dict[str, str]] = []
    findings: List[Dict[str, str]] = []
    secrets_found: List[Dict[str, str]] = []

    stripped = (raw_content or "").strip()
    if not stripped:
        return {"format": "empty", "endpoints": [], "secrets": [], "findings": []}

    # Reject DTD/ENTITY declarations to prevent XXE
    if "<!DOCTYPE" in stripped.upper() or "<!ENTITY" in stripped.upper():
        return {
            "format": "rejected",
            "endpoints": [],
            "secrets": [],
            "findings": [{
                "severity": "HIGH",
                "cwe": "CWE-611",
                "title": "XML External Entity (XXE) Declaration Blocked",
                "detail": "Input contained DOCTYPE/ENTITY declarations and was safely rejected."
            }]
        }

    fmt = "raw_http"
    combined_text = stripped

    if stripped.startswith("<"):
        try:
            root = ET.fromstring(stripped)
            items = root.findall(".//item")
            if items:
                fmt = "burp_xml"
                texts = []
                for item in items[:100]:
                    method = (item.findtext("method") or "GET").strip()
                    url = (item.findtext("url") or "").strip()
                    status = (item.findtext("status") or "").strip()
                    req = _decode_burp_field(item.find("request"))
                    resp = _decode_burp_field(item.find("response"))
                    endpoints.append({"method": method, "url": url, "status": status})
                    texts.append(req + "\n" + resp)

                    # Check missing security headers in HTTP responses
                    resp_lower = resp.lower()
                    if resp and "http/" in resp_lower:
                        if "strict-transport-security" not in resp_lower and url.startswith("https://"):
                            findings.append({
                                "severity": "MEDIUM",
                                "cwe": "CWE-319",
                                "title": "Missing HSTS Header",
                                "detail": f"{url} response lacks Strict-Transport-Security."
                            })
                        if "x-frame-options" not in resp_lower and "frame-ancestors" not in resp_lower:
                            findings.append({
                                "severity": "LOW",
                                "cwe": "CWE-1021",
                                "title": "Clickjacking Protection Missing",
                                "detail": f"{url} lacks X-Frame-Options or CSP frame-ancestors."
                            })
                combined_text = "\n".join(texts)
        except ET.ParseError:
            fmt = "raw_http"

    if fmt == "raw_http":
        for line in stripped.splitlines():
            m = re.match(r"^(GET|POST|PUT|DELETE|PATCH|OPTIONS|HEAD)\s+(\S+)\s+HTTP/", line.strip(), re.IGNORECASE)
            if m:
                endpoints.append({"method": m.group(1).upper(), "url": m.group(2), "status": "-"})

    # Secret & token exposure scan
    seen_secrets = set()
    for label, pattern in SECRET_PATTERNS:
        for match in pattern.findall(combined_text):
            val = match if isinstance(match, str) else match[0]
            masked = val[:6] + "..." + val[-4:] if len(val) > 12 else "***"
            key = (label, masked)
            if key not in seen_secrets:
                seen_secrets.add(key)
                secrets_found.append({"type": label, "masked_value": masked})
                findings.append({
                    "severity": "HIGH",
                    "cwe": "CWE-200 / CWE-798",
                    "title": f"Sensitive Credential/Token Observed ({label})",
                    "detail": f"Detected {label} ({masked}) in captured traffic. Verify transport encryption and rotation."
                })

    # Deduplicate findings
    unique_findings = []
    seen_f = set()
    for f in findings:
        sig = (f["title"], f["detail"])
        if sig not in seen_f:
            seen_f.add(sig)
            unique_findings.append(f)

    return {
        "format": fmt,
        "endpoint_count": len(endpoints),
        "endpoints": endpoints[:25],
        "secrets": secrets_found[:15],
        "findings": unique_findings[:25]
    }

