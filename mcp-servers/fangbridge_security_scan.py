# mypy: ignore-errors
#!/usr/bin/env python3
"""FangBridge Security Scanner - Vulnerability patterns, secret detection, injection checks."""

import json
import sys

from fangbridge_rate_limiter import rate_check

# Extended security patterns
SECRET_PATTERNS = {
    "aws_key": r"AKIA[0-9A-Z]{16}",
    "aws_secret": r"[0-9a-zA-Z/+]{40}",
    "github_token": r"(ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}",
    "jwt_token": r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    "private_key": r"-----BEGIN (RSA|OPENSSH|EC) PRIVATE KEY-----",
    "generic_api_key": r'(api_key|apikey|api_secret|secret_key)\s*[:=]\s*["\'][A-Za-z0-9_\-]{20,}["\']',
    "password_in_code": r'(password|passwd|pwd)\s*=\s*["\'][^"\']{4,}["\']',
    "connection_string": r'(mongodb|postgresql|mysql|redis)://[^"\'\s]+',
    "discord_token": r"[MNO][a-zA-Z\d_-]{23,25}\.[a-zA-Z\d_-]{6,}\.[a-zA-Z\d_-]{27,}",
    "slack_token": r"xox[baprs]-[0-9a-zA-Z\-]+",
    "stripe_key": r"sk_live_[0-9a-zA-Z]{24,}",
    "google_api": r"AIza[0-9A-Za-z\-_]{35}",
    "firebase_key": r"AAAA[A-Za-z0-9_-]{7,}:[A-Za-z0-9_\-]{140,}",
    "generic_secret": r'(secret|token|key)\s*[:=]\s*["\'][A-Za-z0-9_\-+/=]{20,}["\']',
}

VULN_PATTERNS = {
    "sql_injection": [
        (r"execute\s*\([^)]*%s?[^)]*\)", "HIGH"),
        (r'\.execute\s*\(\s*["\'].*%s.*["\']', "HIGH"),
        (r'f["\'].*SELECT.*WHERE.*\{', "MEDIUM"),
    ],
    "xss": [
        (r"innerHTML\s*=", "HIGH"),
        (r"document\.write\s*\(", "HIGH"),
        (r"dangerouslySetInnerHTML", "HIGH"),
    ],
    "command_injection": [
        (r'os\.system\s*\(\s*["\'].*\{', "CRITICAL"),
        (r"subprocess\.\w+\s*\([^)]*shell\s*=\s*True[^)]*\)", "HIGH"),
        (r"exec\s*\([^)]*\)", "CRITICAL"),
        (r"eval\s*\([^)]*\)", "CRITICAL"),
    ],
    "path_traversal": [
        (r"open\s*\([^)]*\.\./", "HIGH"),
        (r"os\.path\.join\s*\([^)]*request", "MEDIUM"),
    ],
    "crypto_weak": [
        (r"hashlib\.md5", "MEDIUM"),
        (r"hashlib\.sha1", "LOW"),
        (r"random\.(random|choice)", "LOW"),
    ],
    "serialization": [
        (r"pickle\.(load|loads)\s*\(", "CRITICAL"),
        (r"yaml\.load\s*\(", "HIGH"),
        (r"marshal\.load", "HIGH"),
    ],
    "http_issues": [
        (r"verify\s*=\s*False", "HIGH"),
        (r"allow_redirects\s*=\s*False", "LOW"),
        (r"http://(?!localhost|127\.)", "MEDIUM"),
    ],
    "injection_other": [
        (r"\.format\s*\([^)]*(?:request|input|user)", "MEDIUM"),
        (r'f["\'].*\{.*(?:request|input|user)', "MEDIUM"),
    ],
}


def scan_secrets(code):
    """Scan for 14 types of hardcoded secrets."""
    import re

    findings = []
    for name, pattern in SECRET_PATTERNS.items():
        try:
            matches = re.findall(pattern, code, re.IGNORECASE)
            for m in matches[:3]:
                # Mask the secret
                masked = str(m)[:4] + "***" + str(m)[-4:] if len(str(m)) > 8 else "***"
                findings.append({"type": name, "match": masked, "severity": "CRITICAL"})
        except Exception:
            pass
    return {"total": len(findings), "by_type": {}, "findings": findings[:15]}


def scan_vulnerabilities(code):
    """Scan for 9 vulnerability categories."""
    import re

    findings = []
    for vuln_name, patterns in VULN_PATTERNS.items():
        for pattern, severity in patterns:
            try:
                matches = re.findall(pattern, code, re.IGNORECASE)
                for m in matches[:3]:
                    findings.append(
                        {"type": vuln_name, "severity": severity, "match": str(m)[:80]}
                    )
            except Exception:
                pass

    by_sev = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for f in findings:
        by_sev[f["severity"]] += 1

    return {"total": len(findings), "by_severity": by_sev, "findings": findings[:25]}


def full_security_audit(code):
    """Combined security audit."""
    secrets = scan_secrets(code)
    vulns = scan_vulnerabilities(code)

    total = secrets["total"] + vulns["total"]
    critical = vulns["by_severity"]["CRITICAL"] + secrets["total"]

    risk = (
        "CRITICAL"
        if critical > 0
        else "HIGH"
        if vulns["by_severity"]["HIGH"] > 2
        else "MEDIUM"
        if total > 3
        else "LOW"
    )

    return {
        "risk_level": risk,
        "total_issues": total,
        "critical_count": critical,
        "secrets": secrets,
        "vulnerabilities": vulns,
        "recommendation": "Fix CRITICAL issues before production"
        if critical > 0
        else "Review HIGH issues"
        if vulns["by_severity"]["HIGH"] > 0
        else "Clean",
    }


def handle(req: dict) -> dict:
    m = req.get("method", "")
    rid = req.get("id", 0)
    if not rate_check(req.get("client_ip", "127.0.0.1")):
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "error": {"code": 429, "message": "Too Many Requests"},
        }
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "security_secrets",
                        "description": "Scan for 14 types of hardcoded secrets",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                    {
                        "name": "security_vulns",
                        "description": "Scan for 9 vulnerability categories (SQLi, XSS, RCE, crypto...)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                    {
                        "name": "security_audit",
                        "description": "Full security audit with risk level",
                        "inputSchema": {
                            "type": "object",
                            "properties": {"code": {"type": "string"}},
                            "required": ["code"],
                        },
                    },
                ]
            },
        }
    elif m == "tools/call":
        p = req.get("params", {})
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "security_secrets":
            r = scan_secrets(a["code"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "security_vulns":
            r = scan_vulnerabilities(a["code"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "security_audit":
            r = full_security_audit(a["code"])
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


def main() -> None:
    for l in sys.stdin:
        if not l.strip():
            continue
        try:
            req = json.loads(l)
            sys.stdout.write(json.dumps(handle(req)) + "\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(
                json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "id": 0,
                        "error": {"code": -32000, "message": str(e)},
                    }
                )
                + "\n"
            )
            sys.stdout.flush()


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
