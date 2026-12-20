#!/usr/bin/env python3
"""
AegisQuant AI — Bug Bounty Vulnerability Report Generator (Markdown + PDF)
Formats findings from HTTP/XML capture audits or header checks into clean
submission-ready Markdown and PDF reports.
"""

import io
from datetime import datetime, timezone
from typing import Dict, Any, List

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False


def generate_bounty_markdown(data: Dict[str, Any]) -> str:
    """
    Generates a clean, submission-ready Markdown Bug Bounty report.
    """
    title = data.get("title", "Security Vulnerability Report").strip()
    target = data.get("target", "https://example.com").strip()
    severity = data.get("severity", "MEDIUM").upper()
    cwe = data.get("cwe", "CWE-200").strip()
    endpoints = data.get("endpoints", [])
    evidence = data.get("evidence", "Observed in captured HTTP traffic.").strip()
    impact = data.get("impact", "Potential unauthorized exposure of sensitive application data.").strip()
    remediation = data.get("remediation", "Enforce strict access controls, rotate exposed tokens, and apply defense-in-depth headers.").strip()

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    ep_lines = "\n".join(f"- `{ep}`" for ep in endpoints) if endpoints else f"- `{target}`"

    return f"""# {title}

- **Target:** `{target}`
- **Severity:** `{severity}`
- **Classification:** `{cwe}`
- **Generated:** {now_str}

## Summary
A security weakness (**{cwe}**) was identified on `{target}` during passive HTTP/header inspection.

## Affected Endpoints
{ep_lines}

## Evidence / Observations
```text
{evidence}
```

## Security Impact
{impact}

## Recommended Remediation
{remediation}
"""


def generate_bounty_pdf(data: Dict[str, Any]) -> io.BytesIO:
    """
    Renders the Bug Bounty report as a downloadable PDF buffer.
    """
    buf = io.BytesIO()
    md_text = generate_bounty_markdown(data)

    if not HAS_REPORTLAB:
        buf.write(md_text.encode("utf-8"))
        buf.seek(0)
        return buf

    doc = SimpleDocTemplate(buf, pagesize=letter, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()
    story = []

    for line in md_text.splitlines():
        clean = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if clean.startswith("# "):
            story.append(Paragraph(f"<b>{clean[2:]}</b>", styles["Title"]))
            story.append(Spacer(1, 10))
        elif clean.startswith("## "):
            story.append(Spacer(1, 8))
            story.append(Paragraph(f"<b>{clean[3:]}</b>", styles["Heading2"]))
        elif clean.startswith("```") or not clean.strip():
            continue
        else:
            story.append(Paragraph(clean, styles["Normal"]))
            story.append(Spacer(1, 4))

    doc.build(story)
    buf.seek(0)
    return buf

