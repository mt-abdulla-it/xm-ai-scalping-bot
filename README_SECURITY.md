# 🛡️ AegisQuant AI — Defensive Cyber Threat Intelligence, SOC & Bug Bounty Workbench

**AegisQuant AI** is an enterprise-grade, Python + Flask security workbench uniting **Passive Reconnaissance**, **Web VAPT / Bug Bounty Auditing**, **Threat Intelligence (OSINT / CTI)**, and **Tamper-Evident Audit Logging** inside a unified dark-mode terminal.

---

## 🏗️ Security Architecture

```mermaid
flowchart LR
    UI["Web Terminal (Tab 5 & 6)"] --> API["Flask REST API (dashboard/server.py)"]
    API --> PIPE["Full Target Audit Pipeline (ThreadPoolExecutor)"]
    PIPE --> OSINT["OSINT & CTI (DNS, WHOIS, crt.sh, CISA KEV, Tor)"]
    PIPE --> RECON["Passive Recon (SSL/TLS SANs, WAF/CDN, SPF/DMARC)"]
    PIPE --> WEB["Web Security (Header Grader, Cookie & CORS Auditor)"]
    API --> BURP["Burp XML / HTTP Capture Analyzer + Endpoint Mapper"]
    API --> JWT["Offline JWT, Hash & Shannon Entropy Inspector"]
    API --> VAULT["SQLite Findings Vault, Scope Guard & Audit Trail"]
    API --> REP["CVSS v3.1 Calculator & Markdown/PDF Reporter"]
```

---

## 🔍 Core Capabilities & OWASP / CWE Coverage

| Capability | Module | Security Standards / CWEs |
| :--- | :--- | :--- |
| **One-Click Full Target Audit** | `ai_engine/full_target_audit.py` | Concurrent passive recon & A–F Risk Scorecard |
| **Burp XML / HTTP Capture Analyzer** | `ai_engine/http_capture_analyzer.py` | `CWE-611` (XXE blocked), `CWE-200` / `CWE-798` (Secrets), `CWE-319` |
| **Attack-Surface Endpoint Mapper** | `ai_engine/endpoint_mapper.py` | Tags IDOR, Auth/Token, SSRF/Redirect, File/Path parameters |
| **Cookie & CORS Misconfig Auditor** | `ai_engine/cookie_cors_auditor.py` | `CWE-614` (`Secure`), `CWE-1004` (`HttpOnly`), `CWE-352`, `CWE-942` (CORS) |
| **Offline JWT & Entropy Inspector** | `ai_engine/token_inspector.py` | Detects `alg: none`, expired `exp`, MD5/SHA/bcrypt, Shannon entropy |
| **SSL/TLS, WAF & Email-Spoofing** | `ai_engine/recon_pro.py`, `bounty_toolkit.py` | `CWE-295` (TLS), `CWE-290` (SPF/DMARC), WAF/CDN fingerprinting |
| **Threat Intel & MITRE ATT&CK** | `ai_engine/osint_cti.py` | IOC Regex, `crt.sh` CT logs, Tor Exit Nodes, CISA KEV, MITRE ATT&CK |
| **CVSS v3.1, Vault & PDF Reporter** | `bounty_toolkit.py`, `bounty_vault.py`, `bounty_reporter.py` | Full CVSS v3.1 scoring, SQLite scope/findings tracking, PDF/MD export |

---

## 🚀 Quick Start

```bash
# 1. Activate virtual environment & install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Run automated security & engine test suite
PYTHONPATH=. pytest tests/ -v

# 3. Launch the web workbench
python3 dashboard/server.py
# Open http://localhost:5000 -> Tab 5: OSINT & Threat Intel
```
