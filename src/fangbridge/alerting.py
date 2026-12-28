"""
FangBridge Alert Manager — Proactive alerting with configurable rules.

Unifies: Sentinel (log scanning) + Predictive (trends) + ErrorBoundary (RAM guard).
Routes to: desktop notifications, log file, SSE events, Telegram (future).

Architecture:
    AlertManager
    ├── Rules (thresholds + conditions from config)
    ├── Collectors (poll sentinel/predictive/error_boundary)
    ├── Channels (notify-send, log, SSE)
    └── History (data/alerts.jsonl, dedup)

Usage:
    from fangbridge.alerting import AlertManager
    am = AlertManager()
    alerts = am.check_all()  # Returns active alerts
    am.alert("ram", "critical", "RAM below 200MB", channels=["desktop", "log"])
"""

import json
import os
import subprocess
import time
from dataclasses import dataclass, field
from typing import Any

BASE = os.path.expanduser("~/.deepseek")
ALERT_FILE = os.path.join(BASE, "data", "alerts.jsonl")
ALERT_HISTORY = os.path.join(BASE, "data", "alert_history.json")

# ═══ Default Rules ═══
DEFAULT_RULES: dict[str, dict[str, Any]] = {
    "ram": {
        "warning_mb": 400,
        "critical_mb": 200,
        "check_interval_s": 60,
        "channels": ["desktop", "log"],
    },
    "disk": {
        "warning_pct": 80,
        "critical_pct": 90,
        "check_interval_s": 300,
        "channels": ["log"],
    },
    "load": {
        "warning": 3.0,
        "critical": 5.0,
        "check_interval_s": 60,
        "channels": ["log"],
    },
    "mcp_health": {
        "warning_failures": 5,
        "critical_failures": 15,
        "check_interval_s": 300,
        "channels": ["desktop", "log"],
    },
    "engram": {
        "check_interval_s": 120,
        "channels": ["log"],
    },
    "openfang": {
        "check_interval_s": 120,
        "channels": ["log"],
    },
    "errors_log": {
        "warning_count": 50,
        "critical_count": 200,
        "check_interval_s": 300,
        "channels": ["desktop", "log"],
    },
}

@dataclass
class Alert:
    source: str
    level: str  # info, warning, critical
    message: str
    value: Any = None
    threshold: Any = None
    ts: float = field(default_factory=time.time)

class AlertManager:
    """Central alerting with rules-based checks and multi-channel delivery."""

    def __init__(self, rules: dict[str, Any] | None = None):
        self.rules: dict[str, dict[str, Any]] = rules or DEFAULT_RULES
        self._last_checks: dict[str, float] = {}
        self._sent_alerts: dict[str, float] = {}  # Dedup key → last sent time
        self._dedup_window = 300  # 5 minutes before re-alerting same condition

    def _should_check(self, name: str) -> bool:
        interval = self.rules.get(name, {}).get("check_interval_s", 60)
        last = self._last_checks.get(name, 0)
        return time.time() - last >= interval

    def _dedup_key(self, source: str, level: str) -> str:
        return f"{source}:{level}"

    def _should_send(self, source: str, level: str) -> bool:
        key = self._dedup_key(source, level)
        last = self._sent_alerts.get(key, 0)
        return time.time() - last >= self._dedup_window

    def _mark_sent(self, source: str, level: str) -> None:
        self._sent_alerts[self._dedup_key(source, level)] = time.time()

    def _sh(self, cmd: str) -> str:
        try:
            return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=3).stdout.strip()  # nosec B602
        except Exception:
            return "0"

    # ═══ Collectors ═══

    def check_ram(self) -> list[Alert]:
        if not self._should_check("ram"):
            return []
        self._last_checks["ram"] = time.time()

        free = int(self._sh("free -m | grep Mem | awk '{print $7}'"))
        rule = self.rules["ram"]
        alerts = []

        if free <= rule["critical_mb"]:
            alerts.append(Alert("ram", "critical",
                f"RAM CRITICAL: {free}MB free (threshold: {rule['critical_mb']}MB)",
                value=free, threshold=rule["critical_mb"]))
        elif free <= rule["warning_mb"]:
            alerts.append(Alert("ram", "warning",
                f"RAM LOW: {free}MB free (threshold: {rule['warning_mb']}MB)",
                value=free, threshold=rule["warning_mb"]))

        return alerts

    def check_disk(self) -> list[Alert]:
        if not self._should_check("disk"):
            return []
        self._last_checks["disk"] = time.time()

        pct = int(self._sh("df -h / | tail -1 | awk '{print $5}' | tr -d '%'"))
        rule = self.rules["disk"]
        alerts = []

        if pct >= rule["critical_pct"]:
            alerts.append(Alert("disk", "critical",
                f"Disk CRITICAL: {pct}% used", value=pct, threshold=rule["critical_pct"]))
        elif pct >= rule["warning_pct"]:
            alerts.append(Alert("disk", "warning",
                f"Disk HIGH: {pct}% used", value=pct, threshold=rule["warning_pct"]))

        return alerts

    def check_load(self) -> list[Alert]:
        if not self._should_check("load"):
            return []
        self._last_checks["load"] = time.time()

        load = float(self._sh("cat /proc/loadavg | awk '{print $1}'"))
        rule = self.rules["load"]
        alerts = []

        if load >= rule["critical"]:
            alerts.append(Alert("load", "critical", f"Load CRITICAL: {load}", value=load, threshold=rule["critical"]))
        elif load >= rule["warning"]:
            alerts.append(Alert("load", "warning", f"Load HIGH: {load}", value=load, threshold=rule["warning"]))

        return alerts

    def check_engram(self) -> list[Alert]:
        if not self._should_check("engram"):
            return []
        self._last_checks["engram"] = time.time()
        alerts = []
        try:
            import urllib.request
            urllib.request.urlopen("http://localhost:7437/health", timeout=3)  # nosec B310
        except Exception:
            alerts.append(Alert("engram", "warning", "Engram daemon unreachable"))
        return alerts

    def check_openfang(self) -> list[Alert]:
        if not self._should_check("openfang"):
            return []
        self._last_checks["openfang"] = time.time()
        alerts = []
        try:
            import urllib.request
            req = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}).encode()
            r = urllib.request.Request("http://127.0.0.1:50051/mcp", data=req,
                                        headers={"Content-Type":"application/json"})
            urllib.request.urlopen(r, timeout=3)  # nosec B310
        except Exception:
            alerts.append(Alert("openfang", "warning", "OpenFang unreachable"))
        return alerts

    def check_errors(self) -> list[Alert]:
        """Check Sentinel log errors."""
        if not self._should_check("errors_log"):
            return []
        self._last_checks["errors_log"] = time.time()
        alerts = []
        try:
            import json as _json
            import subprocess
            req = _json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                              "params":{"name":"sentinel_scan","arguments":{}}})
            r = subprocess.run(["python3", f"{BASE}/mcp-servers/fangbridge_sentinel.py"],
                             input=req+"\n", capture_output=True, text=True, timeout=15,
                             env={**os.environ})
            for line in r.stdout.strip().split("\n"):
                try:
                    resp = _json.loads(line)
                    if "result" in resp:
                        data = _json.loads(resp["result"]["content"][0]["text"])
                        errors = data.get("errors", 0)
                        rule = self.rules["errors_log"]
                        if errors >= rule["critical_count"]:
                            alerts.append(Alert("errors_log", "critical",
                                f"Log errors CRITICAL: {errors} (threshold: {rule['critical_count']})",
                                value=errors, threshold=rule["critical_count"]))
                        elif errors >= rule["warning_count"]:
                            alerts.append(Alert("errors_log", "warning",
                                f"Log errors HIGH: {errors} (threshold: {rule['warning_count']})",
                                value=errors, threshold=rule["warning_count"]))
                except Exception: pass
        except Exception: pass
        return alerts

    def check_all(self) -> dict[str, Any]:
        """Run all checks and return active alerts."""
        all_alerts = []
        for check in [self.check_ram, self.check_disk, self.check_load,
                      self.check_engram, self.check_openfang, self.check_errors]:
            try:
                all_alerts.extend(check())
            except Exception as e:
                all_alerts.append(Alert("alert_manager", "warning", f"Check failed: {e}"))

        # Filter by dedup window
        active = [a for a in all_alerts if self._should_send(a.source, a.level)]

        # Mark as sent
        for a in active:
            self._mark_sent(a.source, a.level)

        # Save to history
        self._save_alerts(active)

        return {
            "ts": time.time(),
            "alerts": [{"source": a.source, "level": a.level, "message": a.message, "ts": a.ts} for a in active],
            "total_checked": len(all_alerts),
            "active": len(active),
        }

    # ═══ Channels ═══

    def send_notification(self, alert: Alert) -> None:
        """Desktop notification via notify-send."""
        try:
            title = f"FangBridge {alert.level.upper()}: {alert.source}"
            subprocess.run(["notify-send", "-i", "dialog-warning" if alert.level != "critical" else "dialog-error",
                          title, alert.message[:200]],
                         env={**os.environ, "DISPLAY": ":0",
                              "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus"},
                         timeout=5)
        except Exception:
            pass

    def send_log(self, alert: Alert) -> None:
        """Write to alert log file."""
        os.makedirs(os.path.dirname(ALERT_FILE), exist_ok=True)
        try:
            with open(ALERT_FILE, "a") as f:
                f.write(json.dumps({"ts": alert.ts, "source": alert.source,
                                    "level": alert.level, "message": alert.message}) + "\n")
        except Exception:
            pass

    def dispatch(self, alerts: list[Alert], channels: list[str] | None = None) -> None:
        """Send alerts to configured channels."""
        for alert in alerts:
            rule_channels = self.rules.get(alert.source, {}).get("channels", ["log"])
            target = channels or rule_channels

            for ch in target:
                if ch == "desktop":
                    self.send_notification(alert)
                elif ch == "log":
                    self.send_log(alert)

    def _save_alerts(self, alerts: list[Alert]) -> None:
        """Persist alerts to history file."""
        try:
            existing = []
            if os.path.exists(ALERT_HISTORY):
                with open(ALERT_HISTORY) as f:
                    existing = json.load(f)

            for a in alerts:
                existing.append({"ts": a.ts, "source": a.source, "level": a.level, "message": a.message})

            # Keep last 500
            existing = existing[-500:]
            with open(ALERT_HISTORY, "w") as f:
                json.dump(existing, f, indent=2)
        except Exception:
            pass

    def get_history(self, limit: int = 20) -> list[dict[str, Any]]:
        """Get recent alert history."""
        if not os.path.exists(ALERT_HISTORY):
            return []
        try:
            with open(ALERT_HISTORY) as f:
                return json.load(f)[-limit:]
        except Exception:
            return []


# Singleton
_alert_mgr: AlertManager | None = None

def get_alert_manager() -> AlertManager:
    global _alert_mgr
    if _alert_mgr is None:
        _alert_mgr = AlertManager()
    return _alert_mgr
