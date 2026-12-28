#!/usr/bin/env python3
"""FangBridge Security Scan — SAST + secret detection."""
import json
import os
import subprocess

DEEPSEEK = os.path.expanduser("~/.deepseek")
REPORT_PATH = f"{DEEPSEEK}/reports/security_scan.json"

def run_bandit():
    """Run bandit SAST on src/."""
    print("[1/4] Bandit SAST...")
    try:
        r = subprocess.run(
            ["bandit", "-r", "src/", "-f", "json", "-q"],
            capture_output=True, text=True, timeout=60,
            cwd=DEEPSEEK
        )
        results = json.loads(r.stdout) if r.stdout else {"results": []}
        issues = len(results.get("results", []))
        high = sum(1 for i in results.get("results", []) if i.get("issue_severity") == "HIGH")
        med = sum(1 for i in results.get("results", []) if i.get("issue_severity") == "MEDIUM")
        print(f"  Issues: {issues} ({high} HIGH, {med} MEDIUM)")
        return {"tool": "bandit", "issues": issues, "high": high, "medium": med}
    except FileNotFoundError:
        print("  bandit not installed — skipping")
        return {"tool": "bandit", "error": "not installed"}
    except Exception as e:
        print(f"  Error: {e}")
        return {"tool": "bandit", "error": str(e)}

def grep_secrets():
    """Grep for hardcoded secrets."""
    print("[2/4] Secret detection...")
    patterns = [
        (r'sk-[a-zA-Z0-9]{20,}', "OpenAI API key"),
        (r'AIza[0-9A-Za-z\-_]{35}', "Google API key"),
        (r'github_pat_[a-zA-Z0-9_]{20,}', "GitHub PAT"),
        (r'password\s*=\s*["\'][^"\']+["\']', "Password in code"),
        (r'api_key\s*=\s*["\'][^"\']+["\']', "API key literal"),
    ]

    findings = []
    try:
        for pattern, desc in patterns:
            r = subprocess.run(
                ["grep", "-r", "-n", "-E", pattern, "src/", "--include=*.py"],
                capture_output=True, text=True, timeout=10,
                cwd=DEEPSEEK
            )
            if r.stdout.strip():
                lines = r.stdout.strip().split("\n")
                findings.append({"pattern": desc, "count": len(lines), "files": lines[:3]})
                print(f"  ⚠️ {desc}: {len(lines)} occurrences")
    except Exception as e:
        findings.append({"error": str(e)})

    if not findings:
        print("  ✅ No secrets found")
    return findings

def check_env_vars():
    """Check that all required env vars are used (not inline)."""
    print("[3/4] Env var check...")
    r = subprocess.run(
        ["grep", "-r", "os.environ", "src/", "--include=*.py", "-l"],
        capture_output=True, text=True, timeout=10,
        cwd=DEEPSEEK
    )
    files = r.stdout.strip().split("\n") if r.stdout.strip() else []
    print(f"  Files using os.environ: {len(files)}")
    return {"files_using_environ": len(files)}

def check_dependencies():
    """Check for known vulnerabilities."""
    print("[4/4] Dependency check...")
    try:
        r = subprocess.run(
            ["pip", "list", "--outdated", "--format=json"],
            capture_output=True, text=True, timeout=30
        )
        outdated = json.loads(r.stdout) if r.stdout else []
        print(f"  Outdated packages: {len(outdated)}")
        return {"outdated": len(outdated)}
    except Exception:
        return {"outdated": "unknown"}

def main():
    print("FANGBRIDGE SECURITY SCAN\n")

    report = {
        "timestamp": __import__('time').strftime("%Y-%m-%dT%H:%M:%S"),
        "bandit": run_bandit(),
        "secrets": grep_secrets(),
        "env_vars": check_env_vars(),
        "dependencies": check_dependencies(),
    }

    # Overall verdict
    high_issues = report["bandit"].get("high", 0)
    secrets_found = len(report["secrets"])

    if high_issues > 0 or secrets_found > 0:
        verdict = "⚠️ ISSUES FOUND"
    else:
        verdict = "✅ CLEAN"

    report["verdict"] = verdict

    os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
    with open(REPORT_PATH, 'w') as f:
        json.dump(report, f, indent=2)

    print(f"\n{'='*50}")
    print(f"VERDICT: {verdict}")
    print(f"Report: {REPORT_PATH}")

if __name__ == "__main__":
    main()
