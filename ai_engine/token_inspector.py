#!/usr/bin/env python3
"""
AegisQuant AI — Offline JWT, Encoding & Secret Entropy Inspector
Decodes JWT claims locally, flags weak signing flags (alg: none / expired exp),
decodes Base64/Hex/URL payloads, identifies hash formats, and computes Shannon entropy.
"""

import re
import math
import json
import base64
import urllib.parse
from datetime import datetime, timezone
from typing import Dict, Any, List


def shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    freq = {ch: text.count(ch) / len(text) for ch in set(text)}
    return round(-sum(p * math.log2(p) for p in freq.values()), 3)


def _b64url_decode(segment: str) -> str:
    padded = segment + "=" * ((4 - len(segment) % 4) % 4)
    return base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8", errors="replace")


def inspect_token_or_payload(raw_input: str) -> Dict[str, Any]:
    """
    Offline inspection of JWTs, encoded strings, hashes, and potential API secrets.
    """
    text = (raw_input or "").strip()
    if not text:
        return {"detected_type": "empty", "entropy": 0.0, "warnings": []}

    entropy = shannon_entropy(text)
    warnings: List[str] = []
    result: Dict[str, Any] = {
        "length": len(text),
        "entropy_bits_per_char": entropy,
        "secret_likelihood": "HIGH (Likely random key/token)" if entropy >= 4.2 and len(text) >= 20 else "LOW / STRUCTURED",
        "warnings": warnings
    }

    # 1. Check JWT (header.payload.signature)
    parts = text.split(".")
    if len(parts) == 3 and all(re.match(r"^[A-Za-z0-9_-]+$", p) for p in parts[:2]):
        try:
            header = json.loads(_b64url_decode(parts[0]))
            payload = json.loads(_b64url_decode(parts[1]))
            alg = str(header.get("alg", "unknown"))
            if alg.lower() == "none":
                warnings.append("CRITICAL: JWT uses 'alg: none' (unsigned token accepted if unvalidated).")
            if not parts[2]:
                warnings.append("HIGH: JWT signature segment is empty.")
            if "exp" in payload and isinstance(payload["exp"], (int, float)):
                exp_dt = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
                result["jwt_expires_utc"] = exp_dt.strftime("%Y-%m-%d %H:%M:%S UTC")
                if exp_dt < datetime.now(timezone.utc):
                    warnings.append("INFO: JWT 'exp' timestamp is already expired.")

            result["detected_type"] = "JWT"
            result["jwt_header"] = header
            result["jwt_payload"] = payload
            return result
        except Exception:
            pass

    # 2. Identify Hash Format
    if re.fullmatch(r"[A-Fa-f0-9]{32}", text):
        result["detected_type"] = "Hash (MD5 / NTLM — 128-bit)"
        return result
    if re.fullmatch(r"[A-Fa-f0-9]{40}", text):
        result["detected_type"] = "Hash (SHA-1 — 160-bit)"
        return result
    if re.fullmatch(r"[A-Fa-f0-9]{64}", text):
        result["detected_type"] = "Hash (SHA-256 — 256-bit)"
        return result
    if re.fullmatch(r"[A-Fa-f0-9]{128}", text):
        result["detected_type"] = "Hash (SHA-512 — 512-bit)"
        return result
    if text.startswith(("$2a$", "$2b$", "$2y$")):
        result["detected_type"] = "Hash (bcrypt)"
        return result

    # 3. Try Base64 / URL decode
    decoded_views: Dict[str, str] = {}
    if "%" in text:
        unquoted = urllib.parse.unquote(text)
        if unquoted != text:
            decoded_views["url_decoded"] = unquoted

    if len(text) >= 4 and len(text) % 4 == 0 and re.fullmatch(r"[A-Za-z0-9+/=_-]+", text):
        try:
            b64_out = base64.b64decode(text).decode("utf-8", errors="strict")
            if b64_out.isprintable():
                decoded_views["base64_decoded"] = b64_out
        except Exception:
            pass

    result["detected_type"] = "Encoded / Secret String" if decoded_views else "Raw String / Token"
    if decoded_views:
        result["decoded"] = decoded_views
    return result

