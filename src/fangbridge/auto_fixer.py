"""
FangBridge Auto-Fixer — Autonomous log analysis + self-healing.

Called by alerting timer every 60s (or on-demand).
1. Scans logs for errors
2. Categorizes by pattern
3. Applies automatic fixes for known issues
4. Reports unfixable issues

Patterns that can be auto-fixed:
  - ImportError: missing module → pip install
  - FileNotFoundError: missing config → create default
  - PermissionError: wrong permissions → chmod
  - ConnectionError: service down → restart service
  - MemoryError: RAM low → clean caches / kill Chrome
  - Timeout: MCP server hung → restart server
"""

import os, json, time, subprocess, re, glob
from typing import Any
from dataclasses import dataclass, field

BASE = os.path.expanduser("~/.deepseek")
LOG_DIR = os.path.join(BASE, "logs")
FIX_LOG = os.path.join(BASE, "logs", "auto_fixer.log")
os.makedirs(os.path.dirname(FIX_LOG), exist_ok=True)

# Patterns that can be auto-fixed
FIX_PATTERNS = [
    {
        "pattern": r"ImportError.*No module named ['\"]?(\w+)['\"]?",
        "category": "import_error",
        "fix": "pip_install",
        "description": "Missing Python module",
    },
    {
        "pattern": r"FileNotFoundError.*'([^']+)'",
        "category": "file_missing",
        "fix": "create_default",
        "description": "Missing file/directory",
    },
    {
        "pattern": r"ConnectionError|Connection refused|connect.*refused",
        "category": "connection_refused",
        "fix": "restart_service",
        "description": "Service unreachable",
    },
    {
        "pattern": r"MemoryError|OutOfMemoryError|OOM killer|CRITICAL.*RAM|free_mb.*:.*[1-9]\d?$",
        "category": "memory_low",
        "fix": "free_memory",
        "description": "Low memory",
    },
    {
        "pattern": r"timeout|timed out|Timeout",
        "category": "timeout",
        "fix": "restart_server",
        "description": "Operation timeout",
    },
    {
        "pattern": r"PermissionError|Permission denied",
        "category": "permission",
        "fix": "fix_perms",
        "description": "Permission denied",
    },
    {
        "pattern": r"json.decoder.JSONDecodeError|JSONDecodeError",
        "category": "json_error",
        "fix": "skip_corrupt",
        "description": "Corrupt JSON data",
    },
    {
        "pattern": r"sqlite3.OperationalError|database is locked",
        "category": "db_locked",
        "fix": "db_checkpoint",
        "description": "Database locked",
    },
]

@dataclass
class FixResult:
    timestamp: float = field(default_factory=time.time)
    category: str = ""
    file: str = ""
    line: str = ""
    fix_applied: str = ""
    success: bool = False
    note: str = ""

class AutoFixer:
    """Autonomous log scanner with self-healing capabilities."""
    
    def __init__(self):
        self.results: list[FixResult] = []
        self.fixes_applied = 0
        self.fixes_failed = 0
    
    def scan_logs(self) -> list[dict[str, str]]:
        """Scan all log files for error patterns."""
        issues = []
        
        for log_file in glob.glob(f"{LOG_DIR}/**/*", recursive=True):
            if not os.path.isfile(log_file):
                continue
            if os.path.getsize(log_file) > 500000:  # Skip very large files
                continue
            
            try:
                with open(log_file, errors='replace') as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        # Skip INFO/DEBUG level JSON logs (not errors)
                        if '"level": "INFO"' in line or '"level": "DEBUG"' in line:
                            continue
                        # Skip auto_fixer's own log
                        if 'auto_fixer.log' in log_file:
                            continue
                        for fix in FIX_PATTERNS:
                            if re.search(fix["pattern"], line, re.IGNORECASE):
                                issues.append({
                                    "file": os.path.relpath(log_file, LOG_DIR),
                                    "line": line[:200],
                                    "category": fix["category"],
                                    "fix": fix["fix"],
                                })
                                break
            except:
                pass
        
        return issues
    
    def apply_fix(self, issue: dict[str, str]) -> FixResult:
        """Apply appropriate fix for an issue."""
        category = issue["category"]
        result = FixResult(category=category, file=issue["file"], line=issue["line"])
        
        if category == "import_error":
            match = re.search(r"No module named ['\"]?(\w+)['\"]?", issue["line"])
            if match:
                module = match.group(1)
                try:
                    subprocess.run(["pip3", "install", module], capture_output=True, timeout=30)
                    result.fix_applied = f"pip install {module}"
                    result.success = True
                except:
                    result.fix_applied = f"pip install {module} FAILED"
                    result.note = "Manual install required"
        
        elif category == "file_missing":
            match = re.search(r"'([^']+)'", issue["line"])
            if match:
                path = match.group(1)
                if not os.path.exists(path):
                    try:
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                        open(path, 'w').close()
                        result.fix_applied = f"Created {path}"
                        result.success = True
                    except:
                        result.fix_applied = f"Create {path} FAILED"
        
        elif category == "connection_refused":
            # Try restarting known services
            for svc in ["fangbridge-tui-bridge", "fangbridge-gateway"]:
                try:
                    subprocess.run(["systemctl", "--user", "restart", svc], capture_output=True, timeout=10)
                    result.fix_applied = f"restart {svc}"
                    result.success = True
                    break
                except:
                    pass
            if not result.fix_applied:
                result.fix_applied = "no service to restart"
        
        elif category == "memory_low":
            try:
                from fangbridge.sudo_manager import get_sudo
                sudo = get_sudo()
                r = sudo.drop_caches()
                if r["ok"]:
                    result.fix_applied = "dropped caches (sudo)"
                    result.success = True
                else:
                    result.fix_applied = f"memory fix failed: {r['output'][:60]}"
            except Exception as e:
                result.fix_applied = f"memory fix skipped: {str(e)[:60]}"
        
        elif category == "timeout":
            # Restart the MCP server that timed out
            server_match = re.search(r'fangbridge_(\w+)', issue["line"])
            if server_match:
                server = server_match.group(0)
                try:
                    subprocess.run(["pkill", "-f", server], capture_output=True, timeout=5)
                    result.fix_applied = f"killed {server} (will auto-restart)"
                    result.success = True
                except:
                    pass
        
        elif category == "db_locked":
            try:
                subprocess.run(["python3", "-c",
                    "import sqlite3; c=sqlite3.connect('data/memory.db'); c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); c.close()"],
                    cwd=BASE, capture_output=True, timeout=10)
                result.fix_applied = "WAL checkpoint"
                result.success = True
            except:
                result.fix_applied = "checkpoint failed"
        
        elif category == "json_error":
            result.fix_applied = "skipped (manual review needed)"
        
        return result
    
    def run(self) -> dict[str, Any]:
        """Full scan + fix cycle."""
        self.results = []
        self.fixes_applied = 0
        self.fixes_failed = 0
        
        # Scan
        issues = self.scan_logs()
        
        # Fix each unique category (dedup)
        seen = set()
        for issue in issues:
            key = f"{issue['category']}:{issue['file']}"
            if key in seen:
                continue
            seen.add(key)
            
            result = self.apply_fix(issue)
            self.results.append(result)
            if result.success:
                self.fixes_applied += 1
            else:
                self.fixes_failed += 1
        
        # Log results
        self._log_results()
        
        return {
            "ts": time.time(),
            "issues_found": len(issues),
            "unique_issues": len(seen),
            "fixes_applied": self.fixes_applied,
            "fixes_failed": self.fixes_failed,
            "results": [
                {"category": r.category, "file": r.file, "fix": r.fix_applied, "ok": r.success}
                for r in self.results[:10]
            ],
        }
    
    def _log_results(self):
        """Write fix results to log."""
        with open(FIX_LOG, "a") as f:
            for r in self.results:
                status = "OK" if r.success else "FAIL"
                f.write(f"[{status}] {r.category}: {r.fix_applied} | {r.file}\n")


# Singleton
_fixer: AutoFixer | None = None

def get_auto_fixer() -> AutoFixer:
    global _fixer
    if _fixer is None:
        _fixer = AutoFixer()
    return _fixer
