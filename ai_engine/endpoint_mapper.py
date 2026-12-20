#!/usr/bin/env python3
"""
AegisQuant AI — Attack-Surface Endpoint & Parameter Tree Mapper
Organizes captured HTTP/XML traffic into a structured Host -> Endpoint -> Parameters
inventory and tags high-value parameter categories for manual security review.
"""

import re
import base64
import urllib.parse
import xml.etree.ElementTree as ET
from typing import Dict, Any, List, Set


PARAM_TAGS = [
    ("Auth/Token", re.compile(r"(token|jwt|auth|session|sid|key|secret|pass|pwd)", re.IGNORECASE)),
    ("Object ID (IDOR)", re.compile(r"(^id$|_id$|user_id|account|uid|uuid|order|invoice|profile)", re.IGNORECASE)),
    ("Redirect/URL (SSRF)", re.compile(r"(url|uri|redirect|next|return|dest|callback|webhook|target)", re.IGNORECASE)),
    ("File/Path", re.compile(r"(file|path|dir|doc|template|upload|download|img)", re.IGNORECASE)),
    ("Query/Search", re.compile(r"(q|query|search|filter|sort|order_by|sql)", re.IGNORECASE)),
]


def _tag_param(name: str) -> List[str]:
    return [label for label, rx in PARAM_TAGS if rx.search(name)]


def _extract_params_from_url_and_body(url: str, body: str) -> Set[str]:
    params: Set[str] = set()
    try:
        parsed = urllib.parse.urlparse(url)
        for k in urllib.parse.parse_qs(parsed.query, keep_blank_values=True).keys():
            params.add(k)
    except Exception:
        pass
    if body:
        for m in re.findall(r"([A-Za-z0-9_.-]{1,40})=", body):
            params.add(m)
        for m in re.findall(r'"([A-Za-z0-9_.-]{1,40})"\s*:', body):
            params.add(m)
    return params


def map_attack_surface(raw_content: str) -> Dict[str, Any]:
    """
    Maps Burp XML or raw HTTP captures into a deduplicated endpoint & parameter tree.
    """
    stripped = (raw_content or "").strip()
    if not stripped or "<!DOCTYPE" in stripped.upper() or "<!ENTITY" in stripped.upper():
        return {"hosts": {}, "total_endpoints": 0, "tagged_params": []}

    tree: Dict[str, Dict[str, Dict[str, Any]]] = {}
    tagged_summary: Dict[str, Set[str]] = {}

    def _record(method: str, full_url: str, body: str = ""):
        parsed = urllib.parse.urlparse(full_url if "://" in full_url else f"https://unknown{full_url}")
        host = parsed.netloc or "unknown"
        path = parsed.path or "/"
        params = _extract_params_from_url_and_body(full_url, body)

        host_map = tree.setdefault(host, {})
        ep_entry = host_map.setdefault(path, {"methods": set(), "params": set()})
        ep_entry["methods"].add(method.upper())
        ep_entry["params"].update(params)

        for p in params:
            for tag in _tag_param(p):
                tagged_summary.setdefault(tag, set()).add(p)

    if stripped.startswith("<"):
        try:
            root = ET.fromstring(stripped)
            for item in root.findall(".//item")[:200]:
                method = (item.findtext("method") or "GET").strip()
                url = (item.findtext("url") or "").strip()
                req_elem = item.find("request")
                req_txt = ""
                if req_elem is not None and req_elem.text:
                    if req_elem.attrib.get("base64", "false").lower() == "true":
                        try:
                            req_txt = base64.b64decode(req_elem.text.strip()).decode("utf-8", errors="ignore")
                        except Exception:
                            req_txt = ""
                    else:
                        req_txt = req_elem.text
                body = req_txt.split("\r\n\r\n", 1)[-1] if "\r\n\r\n" in req_txt else req_txt.split("\n\n", 1)[-1]
                if url:
                    _record(method, url, body)
        except ET.ParseError:
            pass
    else:
        for line in stripped.splitlines():
            m = re.match(r"^(GET|POST|PUT|DELETE|PATCH|OPTIONS|HEAD)\s+(\S+)\s+HTTP/", line.strip(), re.IGNORECASE)
            if m:
                _record(m.group(1), m.group(2), stripped)

    serializable_hosts = {}
    total_eps = 0
    for host, paths in tree.items():
        serializable_hosts[host] = {}
        for path, info in sorted(paths.items()):
            total_eps += 1
            serializable_hosts[host][path] = {
                "methods": sorted(info["methods"]),
                "params": sorted(info["params"])
            }

    return {
        "total_hosts": len(serializable_hosts),
        "total_endpoints": total_eps,
        "hosts": serializable_hosts,
        "tagged_params": {k: sorted(v) for k, v in tagged_summary.items()}
    }

