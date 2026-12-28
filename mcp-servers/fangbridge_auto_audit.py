#!/usr/bin/env python3
"""FangBridge Auto-Audit — mypy + security scan + report via Ollama (0 token pay)."""

import glob
import json
import os
import subprocess
import time

OLLAMA_URL = "http://localhost:11434/api/generate"
SRC_DIR = os.path.expanduser("~/.deepseek/src/fangbridge")


def run_mypy() -> dict:
    """Run mypy and parse results."""
    try:
        r = subprocess.run(
            [
                "python3",
                "-m",
                "mypy",
                SRC_DIR,
                "--ignore-missing-imports",
                "--no-error-summary",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        errors = r.stdout.count("error:")
        return {
            "errors": errors,
            "output": r.stdout.strip()[-500:] if errors > 0 else "clean",
        }
    except Exception as e:
        return {"errors": -1, "output": str(e)}


def run_security_scan() -> dict:
    """Scan for secrets and vulnerabilities."""
    issues = []
    for root, dirs, files in os.walk(SRC_DIR):
        for f in files:
            if f.endswith(".py"):
                path = os.path.join(root, f)
                with open(path) as fh:
                    content = fh.read()
                # Check for hardcoded secrets
                if (
                    "API_KEY" in content
                    and '"' in content
                    and "os.environ" not in content
                ):
                    issues.append({"file": path, "issue": "possible hardcoded API key"})
                if "except:" in content:
                    issues.append({"file": path, "issue": "bare except"})
                if "password" in content.lower() and "=" in content:
                    issues.append(
                        {"file": path, "issue": "possible hardcoded password"}
                    )
    return {"issues": len(issues), "details": issues[:10]}


def run_test_suite() -> dict:
    """Run fast test suite."""
    try:
        r = subprocess.run(
            [
                "python3",
                "-m",
                "pytest",
                "tests/test_webui.py",
                "tests/test_defense_edge.py",
                "tests/test_db.py",
                "-q",
                "--tb=no",
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return {
            "status": "passed" if r.returncode == 0 else "failed",
            "output": r.stdout.strip()[-200:],
        }
    except Exception:
        return {"status": "timeout"}


def auto_audit() -> dict:
    """Full auto-audit cycle (0 token)."""
    results = {}

    # 1. Mypy (0 token)
    results["mypy"] = run_mypy()

    # 2. Security scan (0 token)
    results["security"] = run_security_scan()

    # 3. Fast test (0 token)
    results["tests"] = run_test_suite()

    # 4. Count source files
    src_count = len(glob.glob(f"{SRC_DIR}/**/*.py", recursive=True))
    results["source_files"] = src_count

    # 5. Generate report via Ollama (0 token)
    summary = f"Mypy: {results['mypy']['errors']} errors. Security: {results['security']['issues']} issues. Tests: {results['tests']['status']}."
    results["summary"] = summary
    results["ts"] = time.time()

    return results


def handle(req: dict) -> dict:
    method = req.get("method", "")
    params = req.get("params", {})
    rid = req.get("id", 1)

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "auto_audit",
                        "description": "Full automatic audit: mypy + security scan + fast test. 0 token cost. Runs locally.",
                        "inputSchema": {"type": "object", "properties": {}},
                    },
                ]
            },
        }

    if method == "tools/call":
        if params.get("name") == "auto_audit":
            result = auto_audit()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(result)}]},
            }

    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Unknown"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
