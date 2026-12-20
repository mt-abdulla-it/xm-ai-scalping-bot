#!/usr/bin/env python3
"""
AegisQuant AI — Passive Recon & Security Toolkit Pro
Provides:
6. SSL/TLS Certificate & SAN Domain Inspector
7. robots.txt / sitemap.xml / security.txt Passive Recon Parser
8. WAF & CDN Fingerprinter
9. Smart URL & Parameter Deduplicator
10. Bug Bounty Vault + Scope Bundle Exporter
"""

import re
import ssl
import socket
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Dict, Any, List
from ai_engine.bounty_vault import list_vault_findings
from ai_engine.bounty_scope import list_scope_rules


def inspect_ssl_certificate(domain: str) -> Dict[str, Any]:
    host = re.sub(r"^https?://", "", domain.strip()).split("/")[0].split(":")[0].lower()
    if not host or "." not in host:
        return {"host": host, "error": "Invalid domain"}

    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((host, 443), timeout=5) as sock:
            with ctx.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
                proto = ssock.version()
                not_after = cert.get("notAfter", "")
                days_left = None
                if not_after:
                    exp_dt = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                    days_left = (exp_dt - datetime.now(timezone.utc)).days

                sans = [v for k, v in cert.get("subjectAltName", ()) if k == "DNS"]
                issuer = dict(x[0] for x in cert.get("issuer", ()))
                return {
                    "host": host,
                    "tls_version": proto,
                    "issuer_org": issuer.get("organizationName", issuer.get("commonName", "Unknown")),
                    "expires": not_after,
                    "days_remaining": days_left,
                    "san_count": len(sans),
                    "sans": sans[:30]
                }
    except Exception as e:
        return {"host": host, "error": str(e)}


def parse_well_known_files(domain: str) -> Dict[str, Any]:
    host = re.sub(r"^https?://", "", domain.strip()).split("/")[0].lower()
    if not host or "." not in host:
        return {"host": host, "error": "Invalid domain"}
    base = f"https://{host}"

    def _fetch(path: str) -> str:
        req = urllib.request.Request(base + path, headers={"User-Agent": "AegisQuant-Recon/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.read(65536).decode("utf-8", errors="ignore")
        except Exception:
            return ""

    robots_txt = _fetch("/robots.txt")
    disallowed = [
        line.split(":", 1)[1].strip()
        for line in robots_txt.splitlines()
        if line.lower().startswith("disallow:") and line.split(":", 1)[1].strip()
    ]

    sitemap_txt = _fetch("/sitemap.xml")
    sitemap_urls: List[str] = []
    if sitemap_txt and "<!DOCTYPE" not in sitemap_txt.upper():
        try:
            root = ET.fromstring(sitemap_txt)
            for elem in root.iter():
                if elem.tag.endswith("loc") and elem.text:
                    sitemap_urls.append(elem.text.strip())
                    if len(sitemap_urls) >= 25:
                        break
        except ET.ParseError:
            pass

    security_txt = _fetch("/.well-known/security.txt") or _fetch("/security.txt")
    return {
        "host": host,
        "robots_disallow_count": len(disallowed),
        "robots_disallowed": disallowed[:25],
        "sitemap_sample_urls": sitemap_urls,
        "security_txt_found": bool(security_txt.strip()),
        "security_txt_preview": security_txt[:600] if security_txt else ""
    }


def fingerprint_waf_cdn(target_or_headers: str) -> Dict[str, Any]:
    text = (target_or_headers or "").strip()
    hdr_blob = text.lower()
    target_label = "raw_headers"

    if "\n" not in text and ("." in text or text.startswith(("http://", "https://"))):
        url = text if text.startswith(("http://", "https://")) else "https://" + text
        target_label = url
        req = urllib.request.Request(url, headers={"User-Agent": "AegisQuant-WAFCheck/1.0"}, method="HEAD")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                hdr_blob = "\n".join(f"{k}: {v}" for k, v in r.headers.items()).lower()
        except Exception as e:
            return {"target": url, "detected": [], "error": str(e)}

    signatures = {
        "Cloudflare": ["cf-ray", "cf-cache-status", "__cf_bm", "server: cloudflare"],
        "AWS CloudFront": ["x-amz-cf-id", "x-amz-cf-pop", "via: 1.1 .*cloudfront"],
        "Akamai": ["akamai", "x-akamai-transformed", "ak_bmsc"],
        "Imperva / Incapsula": ["incap_ses", "visid_incap", "x-iinfo"],
        "Sucuri": ["x-sucuri-id", "sucuri/cloudproxy"],
        "Fastly": ["x-served-by", "x-fastly-request-id", "fastly"],
        "ModSecurity": ["mod_security", "modsecurity"]
    }

    detected = [name for name, cues in signatures.items() if any(re.search(c, hdr_blob) for c in cues)]
    return {
        "target": target_label,
        "detected": detected,
        "protected": len(detected) > 0
    }


def deduplicate_urls_by_params(urls_text: str) -> Dict[str, Any]:
    lines = [l.strip() for l in (urls_text or "").splitlines() if l.strip()]
    seen_sigs = set()
    unique_urls: List[str] = []

    for u in lines:
        try:
            p = urllib.parse.urlparse(u if "://" in u else f"https://{u}")
            param_keys = tuple(sorted(urllib.parse.parse_qs(p.query, keep_blank_values=True).keys()))
            sig = (p.netloc.lower(), p.path, param_keys)
            if sig not in seen_sigs:
                seen_sigs.add(sig)
                unique_urls.append(u)
        except Exception:
            continue

    return {
        "input_count": len(lines),
        "unique_count": len(unique_urls),
        "collapsed_count": len(lines) - len(unique_urls),
        "unique_urls": unique_urls[:100]
    }


def export_vault_bundle() -> Dict[str, Any]:
    findings = list_vault_findings()
    scope = list_scope_rules()
    md_lines = [
        "# AegisQuant Bug Bounty Vault & Scope Bundle",
        f"- **Exported:** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        f"- **Total Findings:** {len(findings)}",
        f"- **Scope Rules:** {len(scope)}",
        "",
        "## Scope Rules"
    ]
    for s in scope:
        md_lines.append(f"- `[{s['scope_type']}]` `{s['pattern']}`")
    md_lines.append("")
    md_lines.append("## Saved Findings")
    for f in findings:
        md_lines.append(f"- **[{f['severity']}]** `{f['program']}` — {f['title']} (`{f['status']}`, CVSS `{f['cvss_score']}`) — `{f['target']}`")

    return {
        "finding_count": len(findings),
        "scope_count": len(scope),
        "markdown": "\n".join(md_lines),
        "findings": findings,
        "scope": scope
    }

