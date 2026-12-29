#!/usr/bin/env python3
"""FangBridge Sentinel — diagnostics + gated recovery (Fase260 Batch D).

Hardening contract:
- No free-form shell anywhere: every external command is a fixed argv
  list; the only caller values that reach an argv are validated tokens
  (network interface name) or nothing at all.
- No privilege escalation and no embedded credentials: recovery actions
  run as the current user and the OS policy decides (polkit/systemd).
- Destructive actions (autoheal cleanup/kill, settings rollback,
  network restart, auto-restore) are inert by default. They execute
  only with an explicit ``operator_ok: true`` AND a ``plan`` that is a
  non-empty allowlisted subset of action ids / filenames. A plan entry
  outside the allowlist, a non-boolean ``operator_ok`` or a missing plan
  fails closed with nothing executed.
- Rollback reads only an allowlisted backup directory (direct child of
  the backups dir, ``settings_<timestamp>`` name, no symlinks) whose
  contents are a subset of the settings allowlist plus ``index.json``;
  destinations are fixed. A pre-rollback backup is taken first.
- Autoheal executes only actions that are both planned and currently
  triggered by the scan thresholds. Docker prune and Ollama restart
  are retired (reported, never executed).
- Diagnostics are read-only and deterministic: no log content or
  report is sent to any LLM/provider (no egress from this module
  except the fixed loopback Ollama probe and the fixed ping probe).

No tool here is live/default: the server stays opt-in, core-lite is
unchanged.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

Result = dict[str, Any]

try:
    from fangbridge_rate_limiter import rate_check as _rate_check_impl

    rate_check: Callable[[str], bool] = _rate_check_impl
except ImportError:  # rate limiter is optional; absence must not break scan
    def rate_check(_ip: str) -> bool:
        return True


BASE_DIR = Path(__file__).resolve().parents[1]
SETTINGS_ALLOWLIST: tuple[str, ...] = (
    "config.toml",
    "mcp.json",
    "policy.toml",
    "CAPABILITY-REGISTRY.txt",
)
MAX_SETTINGS_BYTES = 2 * 1024 * 1024
MAX_LOG_FILES = 50
MAX_LOG_TAIL_BYTES = 256 * 1024
BACKUP_NAME_RE = re.compile(r"^settings_\d{8}-\d{6}(-\d+)?$")
IFACE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$")
AUTOHEAL_ACTIONS: frozenset[str] = frozenset(
    {"delete_old_logs", "clean_pycache", "compact_engram",
     "kill_stale_mcp"})
NETWORK_ACTIONS: frozenset[str] = frozenset(
    {"restart_networkmanager", "renew_dhcp"})
ENGRAM_CANDIDATES: tuple[Path, ...] = (
    Path("/home/linuxbrew/.linuxbrew/bin/engram"),
    Path.home() / ".local" / "bin" / "engram",
    Path("/usr/local/bin/engram"),
)
SERVICES: tuple[str, ...] = (
    "fangbridge-gateway", "fangbridge-memory", "bluetooth",
    "NetworkManager")


def _logs_dir() -> Path:
    return BASE_DIR / "logs"


def _backups_dir() -> Path:
    return BASE_DIR / "data" / "backups"


def log(msg: str) -> None:
    print(f"[sentinel] {msg}", file=sys.stderr)


def _run_fixed(argv: list[str],
               timeout: int = 5) -> subprocess.CompletedProcess[str] | None:
    """Run one fixed argv list; never a shell, never caller-built."""
    try:
        return subprocess.run(argv, capture_output=True, text=True,
                              timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None


def _meminfo() -> dict[str, int]:
    out: dict[str, int] = {}
    try:
        for line in Path("/proc/meminfo").read_text(
                encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].endswith(":"):
                try:
                    out[parts[0][:-1]] = int(parts[1])
                except ValueError:
                    continue
    except OSError:
        pass
    return out


def _ram_ok() -> bool:
    """Guard: block tools if < 300 MB available (read-only check)."""
    available_kb = _meminfo().get("MemAvailable")
    if available_kb is None:
        return True
    return available_kb // 1024 > 300


def _ping_online() -> bool:
    r = _run_fixed(["ping", "-c", "1", "-W", "1", "1.1.1.1"], timeout=5)
    return r is not None and r.returncode == 0


def _dns_servers() -> list[str]:
    servers: list[str] = []
    try:
        for line in Path("/etc/resolv.conf").read_text(
                encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) == 2 and parts[0] == "nameserver" and \
                    re.fullmatch(r"[0-9a-fA-F.:]{3,45}", parts[1]):
                servers.append(parts[1])
    except OSError:
        pass
    return servers[:4]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Loopback probe must never follow a redirect off-box."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def,override]
        return None


def _ollama_models() -> int | None:
    # Opener without proxy env and without redirects: a stray
    # HTTP_PROXY must not route the loopback probe (or its response)
    # through an egress proxy, and a 3xx must not leave the box.
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/tags",
            headers={"User-Agent": "FangBridge-Sentinel/260"})
        with opener.open(req, timeout=3) as resp:
            data = json.loads(resp.read(65536).decode(
                "utf-8", errors="replace"))
        models = data.get("models", []) if isinstance(data, dict) else []
        return len(models) if isinstance(models, list) else 0
    except (OSError, urllib.error.URLError, ValueError):
        return None


def _scan_logs() -> Result:
    results: Result = {"scanned": 0, "errors": 0, "warnings": 0,
                       "patterns": {}, "large_log_files": []}
    patterns = {
        "timeout": re.compile(r"timeout|timed out", re.IGNORECASE),
        "connection": re.compile(
            r"connection refused|connection reset|network unreachable",
            re.IGNORECASE),
        "permission": re.compile(
            r"permission denied|access denied|not allowed", re.IGNORECASE),
        "crash": re.compile(r"segfault|core dump|traceback|fatal|panic",
                            re.IGNORECASE),
        "memory": re.compile(
            r"out of memory|OOM|memory allocation|cannot allocate",
            re.IGNORECASE),
        "disk": re.compile(r"no space left|disk full|quota exceeded",
                           re.IGNORECASE),
    }
    logs = _logs_dir()
    try:
        entries = sorted(logs.iterdir(), key=lambda p: p.name)
    except OSError:
        return results
    sizes: list[tuple[int, str]] = []
    for path in entries:
        if results["scanned"] >= MAX_LOG_FILES:
            break
        if path.suffix not in (".log", ".txt") or path.is_symlink():
            continue
        try:
            st = path.stat()
        except OSError:
            continue
        if not path.is_file():
            continue
        sizes.append((st.st_size, path.name))
        results["scanned"] += 1
        try:
            with path.open("rb") as fh:
                if st.st_size > MAX_LOG_TAIL_BYTES:
                    fh.seek(st.st_size - MAX_LOG_TAIL_BYTES)
                text = fh.read(MAX_LOG_TAIL_BYTES).decode(
                    "utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines()[-500:]:
            lower = line.lower()
            if any(w in lower for w in ("error", "fail", "critical")):
                results["errors"] += 1
                for pname, pattern in patterns.items():
                    if pattern.search(line):
                        counts: dict[str, int] = results["patterns"]
                        counts[pname] = counts.get(pname, 0) + 1
            elif "warn" in lower:
                results["warnings"] += 1
    sizes.sort(reverse=True)
    results["large_log_files"] = [
        {"name": name, "size_mb": round(size / 1024 / 1024, 1)}
        for size, name in sizes[:5]]
    return results


def _failed_units(user: bool) -> list[str]:
    argv = ["systemctl"]
    if user:
        argv.append("--user")
    argv += ["list-units", "--state=failed", "--no-legend", "--no-pager"]
    r = _run_fixed(argv, timeout=5)
    if r is None or r.returncode != 0:
        return []
    units: list[str] = []
    for line in r.stdout.splitlines():
        parts = line.split()
        if parts and re.fullmatch(r"[A-Za-z0-9_.@:-]+", parts[0]):
            units.append(parts[0])
    return units[:20]


def _process_counts() -> tuple[int, int]:
    total = 0
    zombies = 0
    try:
        entries = list(Path("/proc").iterdir())
    except OSError:
        return (0, 0)
    for entry in entries:
        if not entry.name.isdigit():
            continue
        total += 1
        try:
            stat = (entry / "stat").read_text(
                encoding="utf-8", errors="replace")
            # state is the field after the parenthesised comm
            state = stat.rsplit(")", 1)[-1].split()[0]
            if state == "Z":
                zombies += 1
        except (OSError, IndexError):
            continue
    return (total, zombies)


def sentinel_scan() -> Result:
    """Deep read-only scan: logs, hardware, services, network, Ollama."""
    results = _scan_logs()
    anomalies: list[str] = []
    diag: Result = {}

    mem = _meminfo()
    if "MemAvailable" in mem:
        diag["ram_free_mb"] = mem["MemAvailable"] // 1024
    if mem.get("SwapTotal"):
        diag["swap_used_pct"] = round(
            100 * (1 - mem.get("SwapFree", 0) / mem["SwapTotal"]))
    try:
        usage = shutil.disk_usage(BASE_DIR if BASE_DIR.exists() else "/")
        diag["disk_used_pct"] = round(100 * usage.used / usage.total)
        diag["disk_free_gb"] = round(usage.free / 1024 ** 3, 1)
    except OSError:
        pass
    try:
        diag["cpu_load"] = [round(x, 2) for x in os.getloadavg()]
    except OSError:
        pass
    try:
        diag["uptime_s"] = int(float(Path("/proc/uptime").read_text(
            encoding="utf-8").split()[0]))
    except (OSError, ValueError, IndexError):
        pass
    try:
        vfs = os.statvfs("/")
        if vfs.f_files:
            diag["inode_used_pct"] = round(
                100 * (1 - vfs.f_ffree / vfs.f_files))
    except OSError:
        pass

    failed_user = _failed_units(user=True)
    failed_system = _failed_units(user=False)
    results["services_failed"] = failed_user
    diag["systemd_failed_system"] = len(failed_system)
    results["warnings"] += len(failed_user)

    r = _run_fixed(["ss", "-tln"], timeout=5)
    if r is not None and r.returncode == 0:
        diag["open_ports"] = sum(
            1 for line in r.stdout.splitlines() if "LISTEN" in line)
    diag["dns_servers"] = _dns_servers()
    diag["internet"] = _ping_online()
    if not diag["internet"]:
        anomalies.append("No internet connectivity (fixed ping probe)")

    total_proc, zombies = _process_counts()
    diag["total_processes"] = total_proc
    diag["zombie_processes"] = zombies
    if zombies > 5:
        anomalies.append(f"{zombies} zombie processes")
    try:
        diag["open_file_handles_self"] = len(
            list(Path("/proc/self/fd").iterdir()))
    except OSError:
        pass
    try:
        diag["logs_dir_size_mb"] = round(sum(
            p.stat().st_size for p in _logs_dir().iterdir()
            if p.is_file() and not p.is_symlink()) / 1024 / 1024, 1)
    except OSError:
        pass
    diag["kernel_oops"] = "unavailable_not_probed"

    models = _ollama_models()
    diag["ollama_models"] = models if models is not None else 0
    if models is None:
        anomalies.append("Ollama API unreachable (loopback)")
    elif models == 0:
        anomalies.append("Ollama running but 0 models loaded")

    if results["errors"] > 100:
        anomalies.append(f"High error rate: {results['errors']} errors")
    counts: dict[str, int] = results["patterns"]
    if counts.get("crash", 0) > 0:
        anomalies.append(f"Crashes detected: {counts['crash']} occurrences")
    if counts.get("memory", 0) > 0:
        anomalies.append(f"Memory issues: {counts['memory']} occurrences")

    results["diagnostics"] = diag
    results["anomalies"] = anomalies
    log(f"Scan: {results['scanned']} files, {results['errors']} errors, "
        f"{results['warnings']} warnings")
    return results


def unified_report() -> Result:
    """Deterministic unified report; nothing is sent to a provider."""
    scan = sentinel_scan()
    services: dict[str, str] = {}
    for svc in SERVICES:
        r = _run_fixed(["systemctl", "is-active", svc], timeout=5)
        state = r.stdout.strip() if r is not None else ""
        services[svc] = state if re.fullmatch(
            r"[a-z-]+", state or "") else "unknown"
    return {
        "ts": time.time(),
        "sections": {
            "sentinel": scan,
            "network": {"online": scan["diagnostics"].get("internet"),
                        "dns": scan["diagnostics"].get("dns_servers")},
            "services": services,
            "ai_analysis": {"status": "removed_no_egress",
                            "note": "diagnostics stay local (Fase260)"},
        },
    }


# ---------------------------------------------------------------- gate
def _validate_gate(args: Result, allowed: frozenset[str],
                   extra_keys: frozenset[str] = frozenset()
                   ) -> tuple[str, list[str]]:
    """Return (state, plan). state: ok | inert | invalid.

    ``ok`` requires operator_ok exactly True and a non-empty plan list
    whose entries are all in ``allowed`` with no duplicates and no
    unknown argument keys. Anything else executes nothing.
    """
    if not isinstance(args, dict):
        return ("invalid", [])
    if set(args) - {"operator_ok", "plan"} - set(extra_keys):
        return ("invalid", [])
    plan = args.get("plan")
    if plan is not None:
        if not isinstance(plan, list) or not plan or \
                len(plan) > len(allowed):
            return ("invalid", [])
        if any(not isinstance(item, str) or item not in allowed
               for item in plan):
            return ("invalid", [])
        if len(set(plan)) != len(plan):
            return ("invalid", [])
    if args.get("operator_ok") is True and plan:
        return ("ok", list(plan))
    if "operator_ok" in args and args.get("operator_ok") is not True \
            and args.get("operator_ok") is not False:
        return ("invalid", [])
    return ("inert", list(plan) if plan else [])


def _inert(allowed: frozenset[str], proposed: list[Any],
           reason: str) -> Result:
    return {
        "status": "gated_inert",
        "executed": False,
        "reason": reason,
        "required": {"operator_ok": True, "plan": sorted(allowed)},
        "proposed_plan": proposed,
    }


def _invalid(allowed: frozenset[str]) -> Result:
    return {
        "error": "invalid gate: operator_ok must be boolean true and plan "
                 "a non-empty allowlisted list; nothing executed",
        "executed": False,
        "allowed_plan": sorted(allowed),
    }


# ------------------------------------------------------- network recover
def network_recover(args: Result | None = None) -> Result:
    """Gated network recovery; inert without operator_ok + plan."""
    args = args or {}
    state, plan = _validate_gate(
        args, NETWORK_ACTIONS, frozenset({"interface"}))
    if state == "invalid":
        return _invalid(NETWORK_ACTIONS)
    if state == "inert":
        return {**_inert(NETWORK_ACTIONS, sorted(NETWORK_ACTIONS),
                         "network restart is destructive: explicit "
                         "operator_ok and plan required"),
                "online": _ping_online()}
    interface = args.get("interface")
    if "renew_dhcp" in plan:
        if not isinstance(interface, str) or \
                not IFACE_RE.fullmatch(interface):
            return {"error": "renew_dhcp requires a validated interface "
                             "name; nothing executed", "executed": False}
    if _ping_online():
        return {"status": "already_online", "executed": False,
                "actions": []}
    actions: list[Result] = []
    if "restart_networkmanager" in plan:
        r = _run_fixed(["systemctl", "restart", "NetworkManager"],
                       timeout=30)
        actions.append({"action": "restart_networkmanager",
                        "ok": bool(r and r.returncode == 0)})
    if "renew_dhcp" in plan:
        r = _run_fixed(["nmcli", "device", "reapply", str(interface)],
                       timeout=30)
        actions.append({"action": "renew_dhcp",
                        "ok": bool(r and r.returncode == 0)})
    return {"status": "online" if _ping_online() else "still_offline",
            "executed": True, "actions": actions}


# ------------------------------------------------------------ backup
def _write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def backup_settings() -> Result:
    """Back up allowlisted settings files (0600 in a 0700 directory)."""
    backups = _backups_dir()
    try:
        backups.mkdir(parents=True, exist_ok=True, mode=0o700)
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_dir = backups / f"settings_{ts}"
        suffix = 1
        while backup_dir.exists() or backup_dir.is_symlink():
            suffix += 1
            backup_dir = backups / f"settings_{ts}-{suffix}"
        backup_dir.mkdir(mode=0o700)
    except OSError as exc:
        return {"error": f"backup failed: {type(exc).__name__}"}
    backed: list[Result] = []
    skipped: list[str] = []
    for name in SETTINGS_ALLOWLIST:
        src = BASE_DIR / name
        if src.is_symlink() or not src.is_file():
            skipped.append(name)
            continue
        try:
            if src.stat().st_size > MAX_SETTINGS_BYTES:
                skipped.append(name)
                continue
            data = src.read_bytes()
            _write_private(backup_dir / name, data)
        except OSError:
            skipped.append(name)
            continue
        backed.append({"file": name,
                       "sha256": hashlib.sha256(data).hexdigest()})
    try:
        _write_private(backup_dir / "index.json", json.dumps(
            {"ts": ts, "files": backed}, indent=2).encode("utf-8"))
    except OSError as exc:
        return {"error": f"backup index failed: {type(exc).__name__}"}
    log(f"Backup: {len(backed)} files to {backup_dir}")
    return {"backup_dir": str(backup_dir), "files": len(backed),
            "files_list": backed, "skipped": skipped}


def _resolve_backup_dir(raw: Any) -> Path | None:
    """Resolve a caller backup reference inside the allowlist only."""
    backups = _backups_dir()
    if raw is None:
        try:
            candidates = sorted(
                p for p in backups.iterdir()
                if BACKUP_NAME_RE.fullmatch(p.name)
                and p.is_dir() and not p.is_symlink())
        except OSError:
            return None
        return candidates[-1] if candidates else None
    if not isinstance(raw, str) or not raw or len(raw) > 512 \
            or "\x00" in raw:
        return None
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = backups / candidate
    if not BACKUP_NAME_RE.fullmatch(candidate.name):
        return None
    try:
        if candidate.parent.resolve() != backups.resolve():
            return None
    except OSError:
        return None
    if candidate.is_symlink() or not candidate.is_dir():
        return None
    return candidate


def _validate_backup_contents(backup_dir: Path,
                              plan: list[str]) -> str | None:
    """Contents allowlist: only settings files + index.json, no links."""
    try:
        entries = {p.name: p for p in backup_dir.iterdir()}
    except OSError:
        return "backup directory unreadable"
    unknown = set(entries) - set(SETTINGS_ALLOWLIST) - {"index.json"}
    if unknown:
        return "backup contains non-allowlisted entries; refused"
    for name, path in entries.items():
        if path.is_symlink() or not path.is_file():
            return "backup contains a symlink or non-file; refused"
        try:
            if path.stat().st_size > MAX_SETTINGS_BYTES:
                return "backup entry too large; refused"
        except OSError:
            return "backup entry unreadable"
    for name in plan:
        if name not in entries:
            return f"planned file not in backup: {name}"
    index = entries.get("index.json")
    if index is not None:
        try:
            data = json.loads(index.read_text(encoding="utf-8"))
            listed = {item.get("file") for item in data.get("files", [])
                      if isinstance(item, dict)}
        except (OSError, ValueError, AttributeError):
            return "backup index invalid; refused"
        if not listed <= set(SETTINGS_ALLOWLIST):
            return "backup index lists non-allowlisted files; refused"
    return None


def rollback_settings(args: Result | None = None) -> Result:
    """Gated rollback of allowlisted settings from an allowlisted dir."""
    args = args or {}
    allowed = frozenset(SETTINGS_ALLOWLIST)
    state, plan = _validate_gate(args, allowed,
                                 frozenset({"backup_dir"}))
    if state == "invalid":
        return _invalid(allowed)
    if state == "inert":
        return _inert(allowed, list(SETTINGS_ALLOWLIST),
                      "rollback overwrites settings: explicit operator_ok "
                      "and a plan of filenames required")
    backup_dir = _resolve_backup_dir(args.get("backup_dir"))
    if backup_dir is None:
        return {"error": "backup_dir not in allowlist (direct child of "
                         "backups dir, settings_<timestamp>, no "
                         "symlink); nothing executed",
                "executed": False}
    problem = _validate_backup_contents(backup_dir, plan)
    if problem:
        return {"error": problem, "executed": False}
    for name in plan:
        dest = BASE_DIR / name
        if dest.is_symlink():
            return {"error": f"destination is a symlink: {name}; "
                             "nothing executed", "executed": False}
    pre = backup_settings()
    if "error" in pre:
        return {"error": "pre-rollback backup failed; rollback aborted",
                "executed": False}
    restored: list[str] = []
    for name in plan:
        data = (backup_dir / name).read_bytes()
        tmp = BASE_DIR / f".{name}.rollback-{os.getpid()}"
        try:
            _write_private(tmp, data)
            os.replace(tmp, BASE_DIR / name)
        except OSError as exc:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return {"error": f"rollback failed on {name}: "
                             f"{type(exc).__name__}",
                    "executed": bool(restored), "restored": restored,
                    "pre_rollback_backup": pre.get("backup_dir")}
        restored.append(name)
    log(f"Rollback: {len(restored)} files from {backup_dir}")
    return {"rollback_from": str(backup_dir), "restored": len(restored),
            "files": restored, "executed": True,
            "pre_rollback_backup": pre.get("backup_dir")}


def auto_save_state() -> Result:
    """Save allowlisted settings before a risky operation."""
    return backup_settings()


def auto_restore_on_error(args: Result | None = None) -> Result:
    """Report ill health and propose rollback; never auto-restore."""
    scan = sentinel_scan()
    if scan["errors"] <= 50 and not scan["anomalies"]:
        return {"status": "healthy", "executed": False,
                "errors": scan["errors"], "anomalies": 0}
    if not args:
        return {**_inert(frozenset(SETTINGS_ALLOWLIST),
                         list(SETTINGS_ALLOWLIST),
                         "errors/anomalies detected but auto-restore is "
                         "retired: gated rollback only"),
                "errors": scan["errors"],
                "anomalies": len(scan["anomalies"])}
    return rollback_settings(args)


# ------------------------------------------------------------ autoheal
def _stale_mcp_pids(limit: int = 5) -> list[int]:
    """Own fangbridge_* processes older than 1h, from /proc only."""
    pids: list[int] = []
    try:
        btime = 0
        for line in Path("/proc/stat").read_text(
                encoding="utf-8", errors="replace").splitlines():
            if line.startswith("btime "):
                btime = int(line.split()[1])
        ticks = os.sysconf("SC_CLK_TCK")
        entries = list(Path("/proc").iterdir())
    except (OSError, ValueError):
        return pids
    now = time.time()
    for entry in entries:
        if len(pids) >= limit or not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid in (os.getpid(), os.getppid()):
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            cmdline = (entry / "cmdline").read_bytes().decode(
                "utf-8", errors="replace")
            if "fangbridge_" not in cmdline or ".py" not in cmdline:
                continue
            stat = (entry / "stat").read_text(
                encoding="utf-8", errors="replace")
            start_ticks = int(stat.rsplit(")", 1)[-1].split()[19])
            started = btime + start_ticks / ticks
            if now - started > 3600:
                pids.append(pid)
        except (OSError, ValueError, IndexError):
            continue
    return pids


def _autoheal_proposals(scan: Result) -> list[Result]:
    diag: Result = scan.get("diagnostics", {})
    proposals: list[Result] = []
    disk_pct = diag.get("disk_used_pct")
    if isinstance(disk_pct, (int, float)) and disk_pct > 90:
        proposals.append({"action": "delete_old_logs",
                          "reason": f"disk {disk_pct}% > 90%",
                          "scope": "logs/*.log older than 7 days, "
                                   "regular files only, cap 100"})
    free_mb = diag.get("ram_free_mb")
    if isinstance(free_mb, (int, float)) and free_mb < 500:
        proposals.append({"action": "clean_pycache",
                          "reason": f"free RAM {free_mb}MB < 500MB",
                          "scope": "__pycache__ dirs under repo root, "
                                   "no symlink traversal, cap 100"})
        proposals.append({"action": "compact_engram",
                          "reason": f"free RAM {free_mb}MB < 500MB",
                          "scope": "fixed engram binary, argv compact"})
    stale = _stale_mcp_pids()
    if stale:
        proposals.append({"action": "kill_stale_mcp",
                          "reason": "own fangbridge_* processes > 1h",
                          "pids": stale, "signal": "SIGTERM"})
    return proposals


def _delete_old_logs() -> Result:
    deleted: list[str] = []
    cutoff = time.time() - 7 * 86400
    try:
        entries = sorted(_logs_dir().iterdir(), key=lambda p: p.name)
    except OSError:
        return {"action": "delete_old_logs", "ok": False, "deleted": []}
    for path in entries:
        if len(deleted) >= 100:
            break
        if path.suffix != ".log" or path.is_symlink() \
                or not path.is_file():
            continue
        try:
            if path.stat().st_mtime >= cutoff:
                continue
            path.unlink()
            deleted.append(path.name)
        except OSError:
            continue
    return {"action": "delete_old_logs", "ok": True, "deleted": deleted}


def _clean_pycache() -> Result:
    removed = 0
    visited = 0
    root = BASE_DIR.resolve()
    for dirpath, dirnames, _filenames in os.walk(root, followlinks=False):
        visited += 1
        if removed >= 100 or visited > 5000:
            break
        dirnames[:] = [d for d in dirnames
                       if not Path(dirpath, d).is_symlink()]
        if Path(dirpath).name == "__pycache__" \
                and Path(dirpath) != root:
            try:
                if Path(dirpath).resolve().is_relative_to(root):
                    shutil.rmtree(dirpath)
                    removed += 1
                    dirnames[:] = []
            except OSError:
                continue
    return {"action": "clean_pycache", "ok": True, "removed_dirs": removed}


def _compact_engram() -> Result:
    for candidate in ENGRAM_CANDIDATES:
        if candidate.is_file() and os.access(candidate, os.X_OK):
            r = _run_fixed([str(candidate), "compact"], timeout=30)
            return {"action": "compact_engram",
                    "ok": bool(r and r.returncode == 0)}
    return {"action": "compact_engram", "ok": False,
            "note": "engram binary not found in allowlist"}


def _kill_stale_mcp(pids: list[int]) -> Result:
    killed: list[int] = []
    for pid in _stale_mcp_pids():
        if pid not in pids:
            continue
        try:
            os.kill(pid, signal.SIGTERM)
            killed.append(pid)
        except OSError:
            continue
    return {"action": "kill_stale_mcp", "ok": True, "killed": killed}


def sentinel_autoheal(args: Result | None = None) -> Result:
    """Plan-only by default; gated execution of triggered actions."""
    args = args or {}
    state, plan = _validate_gate(args, AUTOHEAL_ACTIONS)
    if state == "invalid":
        return _invalid(AUTOHEAL_ACTIONS)
    scan = sentinel_scan()
    proposals = _autoheal_proposals(scan)
    base: Result = {
        "scan_before": {"errors": scan["errors"],
                        "warnings": scan["warnings"],
                        "anomalies": len(scan["anomalies"])},
        "proposed_plan": proposals,
        "retired": ["docker_prune", "ollama_restart"],
    }
    if state == "inert":
        return {**base, "status": "gated_inert", "executed": False,
                "actions": [], "healed": False,
                "required": {"operator_ok": True,
                             "plan": sorted(AUTOHEAL_ACTIONS)}}
    triggered = {p["action"]: p for p in proposals}
    actions: list[Result] = []
    for action in plan:
        if action not in triggered:
            actions.append({"action": action, "ok": False,
                            "skipped": "not_triggered"})
        elif action == "delete_old_logs":
            actions.append(_delete_old_logs())
        elif action == "clean_pycache":
            actions.append(_clean_pycache())
        elif action == "compact_engram":
            actions.append(_compact_engram())
        elif action == "kill_stale_mcp":
            actions.append(_kill_stale_mcp(
                list(triggered[action].get("pids", []))))
    scan_after = sentinel_scan()
    return {**base, "status": "executed", "executed": True,
            "actions": actions,
            "healed": any(a.get("ok") for a in actions),
            "scan_after": {"errors": scan_after["errors"],
                           "warnings": scan_after["warnings"],
                           "anomalies": len(scan_after["anomalies"])}}


# ---------------------------------------------------------------- MCP
_GATE_PROPS: dict[str, Any] = {
    "operator_ok": {"type": "boolean",
                  "description": "explicit operator approval; must be true"},
    "plan": {"type": "array", "items": {"type": "string"},
             "description": "allowlisted action ids / filenames"},
}

TOOLS: list[tuple[str, str, dict[str, Any]]] = [
    ("sentinel_scan", "Deep read-only log/system scan", {}),
    ("sentinel_report", "Deterministic unified report (no egress)", {}),
    ("sentinel_network_recover",
     "Gated network recovery: inert without operator_ok + plan",
     {**_GATE_PROPS, "interface": {"type": "string"}}),
    ("sentinel_backup", "Backup allowlisted settings (0600/0700)", {}),
    ("sentinel_rollback",
     "Gated rollback from allowlisted backup dir; inert by default",
     {**_GATE_PROPS, "backup_dir": {"type": "string"}}),
    ("sentinel_autosave", "Auto-save allowlisted settings", {}),
    ("sentinel_autorestore",
     "Health check + gated rollback proposal; never auto-restores",
     {**_GATE_PROPS, "backup_dir": {"type": "string"}}),
    ("sentinel_autoheal",
     "Plan-only autoheal; destructive actions gated by operator_ok + plan",
     dict(_GATE_PROPS)),
]


def _schema(tool: tuple[str, str, dict[str, Any]]) -> Result:
    name, desc, props = tool
    return {"name": name, "description": desc,
            "inputSchema": {"type": "object", "properties": props}}


def handle(req: dict[str, Any]) -> Result:
    method = req.get("method", "")
    rid = req.get("id", 0)
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": rid,
                "result": {"tools": [_schema(t) for t in TOOLS]}}
    if method != "tools/call":
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": "method not found"}}
    if not _ram_ok():
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": 503,
                          "message": "System busy — low RAM, retry later"}}
    client_ip = req.get("client_ip", "127.0.0.1")
    if not rate_check(client_ip if isinstance(client_ip, str)
                      else "127.0.0.1"):
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": 429, "message": "Too Many Requests"}}
    params = req.get("params", {})
    if not isinstance(params, dict):
        params = {}
    name = params.get("name", "")
    args = params.get("arguments", {})
    if not isinstance(args, dict):
        args = {"_invalid_arguments": True}
    handlers: dict[str, Callable[[], Result]] = {
        "sentinel_scan": sentinel_scan,
        "sentinel_report": unified_report,
        "sentinel_network_recover": lambda: network_recover(args),
        "sentinel_backup": backup_settings,
        "sentinel_rollback": lambda: rollback_settings(args),
        "sentinel_autosave": auto_save_state,
        "sentinel_autorestore": lambda: auto_restore_on_error(args),
        "sentinel_autoheal": lambda: sentinel_autoheal(args),
    }
    try:
        result: Result = handlers[name]() if name in handlers \
            else {"error": "unknown tool"}
    except Exception as exc:  # never echo exception text to the model
        result = {"error": f"tool failed: {type(exc).__name__}"}
    return {"jsonrpc": "2.0", "id": rid,
            "result": {"content": [{
                "type": "text",
                "text": json.dumps(result, ensure_ascii=False,
                                   default=str)}]}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)  # type: ignore[no-untyped-call]
