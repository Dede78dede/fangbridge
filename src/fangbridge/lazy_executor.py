"""Fase137/139 — executor lazy+RAM shadow, uno alla volta.

Utente/LLM propongono un id catalogo; admission deterministica FangBridge
decide e solo componenti CLI/libreria one-shot in allowlist esplicita
possono partire. Nessuna command string libera, nessuno shell, nessuna
promozione live/default: l'executor stesso resta shadow/opt-in.

Enforcement: reservation RAM atomica su ledger SQLite 600, systemd user
scope transient (MemoryHigh/Max/SwapMax/CPUQuota/TasksMax) quando
disponibile, fallback bounded process-group con cap output, deadline
monotonic, TERM/grace/KILL/reap. Outcome privacy-safe: hash task e
metadati, mai prompt/query/argomenti/output/segreti nel ledger.
Timeout = outcome_unknown, nessun retry automatico.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import selectors
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from fangbridge.discoverability import data_allowed, load_catalog, search, web_egress
from fangbridge.lazy_integration import CORE_IDS, PRIVILEGED, admit
from fangbridge.ram_manager import admit_ram, dynamic_budget, ram_class, snapshot

ROOT = Path(__file__).resolve().parents[2]
def _default_ledger() -> Path:
    override = os.environ.get("FANG_LAZY_EXECUTOR_LEDGER")
    if override:
        return Path(override).expanduser()
    state = os.environ.get("XDG_STATE_HOME")
    base = Path(state).expanduser() if state else Path.home() / ".local/state"
    return base / "fangbridge" / "lazy-executor" / "lazy-executor.sqlite3"


DEFAULT_LEDGER = _default_ledger()
APPROVED_STATE_DIR = DEFAULT_LEDGER.parent
PROTECTED_POLICY_PATHS = (
    "src/fangbridge/lazy_executor.py",
    "src/fangbridge/lazy_integration.py",
    "src/fangbridge/discoverability.py",
    "src/fangbridge/ram_manager.py",
    "config/tool-catalog.json", "config/component-state.json",
    "config/sandbox-profiles.json", "config/budget-policy.toml",
    "hooks/tool_call_before_gate.py", "instructions/fangbridge-core.md",
)
OUTPUT_CAP = 65536
DISPLAY_CAP = 8000

# Allowlist esplicita: id catalogo -> template argv relativo ROOT.
# {query} e {arg} sono sostituiti come singoli argv, mai via shell.
# Solo CLI one-shot read-only/sicure live/opt-in + infrastruttura shadow
# lazy/ram. MCP/profili/shadow-eval/blocked/excluded non sono qui.
ALLOWLIST: dict[str, list[str]] = {
    "discoverability": ["scripts/fang-discover", "route", "{query}",
                        "--data-class", "{data_class}"],
    "cohesion-check": ["scripts/fang-cohesion-check"],
    "observability": ["scripts/fang-observability", "--days", "1", "--json"],
    "lazy-integration": ["scripts/fang-lazy-select", "plan", "{query}",
                         "--data-class", "{data_class}"],
    "ram-manager": ["scripts/fang-ram-manager", "status"],
    "arxiv-subset": ["scripts/fang-arxiv", "search", "{query}"],
    "exa-public": ["scripts/fang-exa-public", "search", "{query}"],
    "firecrawl-public": ["scripts/fang-firecrawl-public", "search", "{query}"],
    "semgrep-local": ["scripts/fang-semgrep-local", "--data-class",
                      "{data_class}", "{arg}"],
    "safedep-vet": ["scripts/fang-safedep-public", "--data-class",
                    "{data_class}", "{external_arg}"],
    "jscpd-clones": ["scripts/fang-jscpd", "{arg}", "--min-lines", "5"],
    "markitdown-local": ["scripts/fang-markitdown", "{arg}"],
    "gap-check": ["scripts/fang-gap-check"],
    "launcher-dashboard": ["scripts/fangbridge-launcher", "--dashboard-json"],
    "sandbox-quota": ["scripts/fang-quota-plan", "quota",
                      "--data-class", "{data_class}"],
    "discovery-quality": ["scripts/fang-quality-gate", "report"],
    "vnext-r8-e2e": ["scripts/fang-e2e-check", "--json"],
    "freelm-pool": ["scripts/fang-freelm", "--help"],
}
# Shadow ammessi solo come infrastruttura executor stessa (CLI locale
# read-only); gli altri shadow restano eval/plan senza dispatch.
SHADOW_INFRA = {"lazy-integration", "ram-manager", "lazy-executor"}
SYNTHETIC_ID = "synthetic-ram-probe"


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _safe_external_arg(value: str) -> str:
    """SafeDep: solo target public fuori repo sotto /tmp, mai home/segreti."""
    value = _safe_arg(value)
    p = Path(value)
    if not p.is_absolute() or ".." in p.parts:
        raise ValueError("target SafeDep deve essere assoluto sotto /tmp")
    try:
        p.resolve().relative_to(Path("/tmp").resolve())
    except Exception as exc:
        raise ValueError("target SafeDep solo sotto /tmp") from exc
    return value


def _safe_arg(value: str, *, path: bool = False) -> str:
    value = str(value or "").strip()
    if not value or len(value) > 500 or "\x00" in value:
        raise ValueError("argomento vuoto/troppo lungo")
    if path:
        # Solo path relativi dentro repo, niente traversal/assoluti.
        p = Path(value)
        if p.is_absolute() or ".." in p.parts:
            raise ValueError("path deve essere relativo dentro repo")
    return value


class ExecutorLedger:
    """Reservation + outcome, SQLite 600, dir dedicata 700, niente contenuti.

    Fase139: state dir dedicata lazy-executor/ approvabile in sandbox
    CodeWhale senza concedere l'intera ~/.local/state/fangbridge, che
    contiene altri DB/ledger. Migrazione one-shot dal vecchio path
    sibling via SQLite backup, vecchio file conservato.
    """

    def __init__(self, path: Path | str = DEFAULT_LEDGER):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        legacy = self.path.parent.parent / "lazy-executor.sqlite3"
        if (self.path == DEFAULT_LEDGER and not self.path.exists()
                and legacy.exists()):
            src = sqlite3.connect(f"file:{legacy}?mode=ro", uri=True)
            try:
                dst = sqlite3.connect(self.path)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
            finally:
                src.close()
        try:
            os.chmod(self.path.parent, 0o700)
        except OSError:
            pass
        self.db = sqlite3.connect(self.path, timeout=5)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS reservations(
          id TEXT PRIMARY KEY, ts REAL, component TEXT, ram_mb INTEGER,
          ram_class TEXT, state TEXT, pid INTEGER, expires REAL)""")
        self.db.execute("""CREATE TABLE IF NOT EXISTS outcomes(
          id INTEGER PRIMARY KEY, ts REAL, task_hash TEXT, component TEXT,
          proposer TEXT, data_class TEXT, decision TEXT, outcome TEXT,
          exit_code INTEGER, latency_ms REAL, ram_declared_mb INTEGER,
          ram_peak_mb REAL, pss_peak_mb REAL, rss_peak_mb REAL,
          scope TEXT, psi_pre TEXT, psi_post TEXT, swap_pre_mb INTEGER,
          swap_post_mb INTEGER, load_pre REAL, load_post REAL,
          memory_peak_mb REAL, memory_events TEXT, critical INTEGER)""")
        self.db.commit()
        for suffix in ("", "-wal", "-shm"):
            try:
                os.chmod(str(self.path) + suffix, 0o600)
            except OSError:
                pass

    def close(self) -> None:
        self.db.close()

    def _expire(self) -> None:
        self.db.execute(
            "UPDATE reservations SET state='expired' "
            "WHERE state IN ('reserved','committed') AND expires < ?",
            (time.time(),))

    def reserve(self, component: str, ram_mb: int, timeout: float,
                snap: dict[str, Any] | None = None,
                operator_gate: bool = False) -> dict[str, Any]:
        """Reservation atomica: concorrenza per classe + budget dinamico."""
        cls = ram_class(ram_mb)
        rid = uuid.uuid4().hex[:16]
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self._expire()
            rows = self.db.execute(
                "SELECT ram_mb, ram_class FROM reservations "
                "WHERE state IN ('reserved','committed')").fetchall()
            used = sum(r[0] for r in rows)
            heavy = sum(1 for r in rows if r[1] in ("heavy", "xheavy"))
            counts = {c: sum(1 for r in rows if r[1] == c)
                      for c in ("light", "medium", "heavy", "xheavy")}
            reasons: list[str] = []
            if cls == "light" and counts["light"] >= 3:
                reasons.append("light concurrency max3")
            if cls == "medium" and counts["medium"] >= 2:
                reasons.append("medium concurrency max2")
            decision = admit_ram(ram_mb, used_mb=used, heavy_running=heavy,
                                 snap=snap, operator_gate=operator_gate)
            if decision["decision"] == "deny":
                reasons.extend(decision["reasons"])
            if reasons:
                self.db.execute("ROLLBACK")
                return {"decision": "deny", "reasons": reasons,
                        "used_mb": used, "heavy_running": heavy,
                        "ram_decision": decision}
            self.db.execute(
                "INSERT INTO reservations VALUES(?,?,?,?,?,?,?,?)",
                (rid, time.time(), component, ram_mb, cls, "reserved",
                 None, time.time() + timeout + 120))
            self.db.execute("COMMIT")
            return {"decision": "admit", "reservation_id": rid,
                    "ram_class": cls, "used_before_mb": used,
                    "ram_decision": decision}
        except Exception:
            try:
                self.db.execute("ROLLBACK")
            except Exception:
                pass
            raise

    def commit(self, rid: str, pid: int | None) -> None:
        self.db.execute(
            "UPDATE reservations SET state='committed', pid=? WHERE id=?",
            (pid, rid))
        self.db.commit()

    def release(self, rid: str) -> None:
        self.db.execute(
            "UPDATE reservations SET state='released' WHERE id=?", (rid,))
        self.db.commit()

    def active(self) -> list[dict[str, Any]]:
        self._expire()
        self.db.commit()
        return [{"id": r[0], "component": r[1], "ram_mb": r[2],
                 "ram_class": r[3], "state": r[4]}
                for r in self.db.execute(
                    "SELECT id,component,ram_mb,ram_class,state "
                    "FROM reservations WHERE state IN "
                    "('reserved','committed') ORDER BY ts")]

    def record_outcome(self, **kw: Any) -> int:
        cols = ["ts", "task_hash", "component", "proposer", "data_class",
                "decision", "outcome", "exit_code", "latency_ms",
                "ram_declared_mb", "ram_peak_mb", "pss_peak_mb",
                "rss_peak_mb", "scope", "psi_pre", "psi_post",
                "swap_pre_mb", "swap_post_mb", "load_pre", "load_post",
                "memory_peak_mb", "memory_events", "critical"]
        vals = [kw.get(c) for c in cols]
        vals[0] = time.time()
        cur = self.db.execute(
            f"INSERT INTO outcomes({','.join(cols)}) "
            f"VALUES({','.join('?' * len(cols))})", vals)
        self.db.commit()
        return int(cur.lastrowid or 0)

    def summary(self) -> dict[str, Any]:
        rows = self.db.execute(
            "SELECT outcome, COUNT(*) FROM outcomes GROUP BY outcome").fetchall()
        return {"ledger": str(self.path), "mode": oct(self.path.stat().st_mode & 0o777),
                "active_reservations": self.active(),
                "outcomes": dict(rows),
                "total_outcomes": sum(r[1] for r in rows)}


def _entry(root: Path, component: str) -> dict[str, Any] | None:
    catalog = load_catalog(root / "config" / "tool-catalog.json")
    for e in catalog.get("entries", []):
        if e.get("id") == component:
            return e
    return None


def admission(component: str, *, data_class: str = "internal",
              proposer: str = "user", allow_heavy: bool = False,
              root: Path = ROOT,
              synthetic_ram_mb: int | None = None,
              ram_snapshot: dict[str, Any] | None = None) -> dict[str, Any]:
    """Admission deterministica executor: catalogo + allowlist + gate."""
    if proposer not in ("user", "llm", "router"):
        raise ValueError("proposer deve essere user|llm|router")
    if component == SYNTHETIC_ID:
        ram = int(synthetic_ram_mb or 0)
        decision = admit_ram(ram, operator_gate=allow_heavy, snap=ram_snapshot)
        reasons = list(decision["reasons"]) if decision["decision"] == "deny" else []
        if data_class == "secret":
            reasons.append("synthetic probe non per secret")
        return {"id": component, "state": "shadow", "kind": "synthetic",
                "ram_mb": ram, "ram_class": ram_class(ram),
                "decision": "deny" if reasons else "admit_lazy_one_at_a_time",
                "mechanism": "synthetic_one_shot_then_unload",
                "reasons": reasons or ["probe sintetico esplicito entro RAM"],
                "ram_decision": decision, "proposer": proposer}
    entry = _entry(root, component)
    if entry is None:
        return {"id": component, "decision": "deny", "mechanism": "none",
                "reasons": ["id fuori catalogo curato: LLM non inventa capability"]}
    budget = dynamic_budget()
    step = admit(entry, data_class=data_class, proposer=proposer,
                 allow_heavy=allow_heavy, used_ram=0, used_schema=0,
                 max_ram_mb=int(budget["additional_cap_mb"]),
                 max_schema_tokens=3500)
    reasons = list(step["reasons"]) if step["decision"] == "deny" else []
    state, kind = str(entry.get("state")), str(entry.get("kind") or "")
    if component in CORE_IDS:
        reasons.append("core-lite gia in sessione: executor non lo ricarica")
    if kind in ("mcp", "mcp-profile"):
        reasons.append("MCP/profilo: restart sessione dichiarato, "
                       "non attach mid-session, executor non dispatcha")
    if state == "shadow" and component not in SHADOW_INFRA:
        reasons.append("shadow: solo eval/plan, nessun dispatch executor")
    if not data_allowed(entry, data_class):
        reasons.append("classe dati negata da predicato Fase139")
    if data_class == "internal" and entry.get("cost") == "free":
        reasons.append("INTERNAL mai free remoto")
    if data_class == "secret" and (web_egress(entry)
                                   or entry.get("cost") == "free"):
        reasons.append("SECRET mai web/free, anche pay: invariante esplicita")
    if component not in ALLOWLIST:
        reasons.append("fuori allowlist executor CLI one-shot sicuri")
    if reasons:
        step = {**step, "decision": "deny", "mechanism": "none",
                "reasons": reasons}
    step["allowlisted"] = component in ALLOWLIST
    step["executor_state"] = "shadow"
    return step


def shortlist(query: str, *, data_class: str = "internal",
              limit: int = 3, root: Path = ROOT) -> dict[str, Any]:
    """Shortlist admitted-first Fase139.

    Discover e executor usano stesso pool ampio: prima admission su
    candidati scored, poi max3 ammessi. Se nessuno ammesso, mostra max3
    negati con motivi. Evita profile-web davanti ad arxiv-subset.
    """
    catalog = load_catalog(root / "config" / "tool-catalog.json")
    hits = search(query, data_class=data_class, limit=3,
                  include_blocked=True, allow_heavy=True,
                  max_ram_mb=100000, max_schema_tokens=100000,
                  catalog=catalog, candidate_limit=25)
    evaluated = []
    for hit in hits:
        step = admission(str(hit.get("id")), data_class=data_class,
                         proposer="router", root=root)
        evaluated.append({"id": hit.get("id"), "state": hit.get("state"),
                          "score": hit.get("score"),
                          "decision": step["decision"],
                          "ram_mb": step.get("ram_mb"),
                          "ram_p95_mb": step.get("ram_p95_mb"),
                          "mechanism": step.get("mechanism"),
                          "command": (f"scripts/fang-lazy-executor run "
                                      f"--id {hit.get('id')} "
                                      f"--data-class {data_class}")
                          if step["decision"] != "deny" else None,
                          "reasons": step.get("reasons", [])[:2]})
    admitted_all = [i for i in evaluated if i["decision"] != "deny"]
    denied_all = [i for i in evaluated if i["decision"] == "deny"]
    admitted = admitted_all[:3]
    items = admitted if admitted else denied_all[:3]
    lines = ["[FangBridge lazy-executor shadow max3 admitted-first]"]
    for i in admitted:
        lines.append(f"- {i['id']} [{i['state']} RAMp95={i['ram_p95_mb']}MB] "
                     f"{i['command']}")
    hint = None
    if not admitted and data_class != "public":
        hint = ("nessun ammesso per data_class=" + data_class +
                ": se il bisogno e' public, riprova esplicitamente "
                "--data-class public (mai dedurre public da internal/secret)")
    return {"schema": "fangbridge.lazy-shortlist/2", "items": items,
            "data_class": data_class, "hint": hint,
            "admitted": admitted, "denied_considered": denied_all[:3],
            "candidate_pool": len(evaluated),
            "hook_text": "\n".join(lines)[:700] if admitted else ""}


def _argv(component: str, *, query: str, arg: str, data_class: str,
          root: Path, synthetic_ram_mb: int, synthetic_sleep: float) -> list[str]:
    if component == SYNTHETIC_ID:
        code = (
            "import time,sys; mb=int(sys.argv[1]); sec=float(sys.argv[2]);"
            "buf=bytearray(mb*1024*1024);"
            "[buf.__setitem__(i,1) for i in range(0,len(buf),4096)];"
            "print(f'synthetic alloc_mb={mb} sleep={sec}',flush=True);"
            "time.sleep(sec); print('synthetic done',flush=True)")
        return [sys.executable, "-c", code, str(synthetic_ram_mb),
                str(synthetic_sleep)]
    template = ALLOWLIST[component]
    out = []
    for part in template:
        if part == "{query}":
            out.append(_safe_arg(query or "fangbridge"))
        elif part == "{arg}":
            out.append(_safe_arg(arg or "src", path=True))
        elif part == "{external_arg}":
            out.append(_safe_external_arg(arg))
        elif part == "{data_class}":
            out.append(data_class)
        else:
            out.append(str(root / part) if part.startswith("scripts/") else part)
    return out


def _scope_command(argv: list[str], unit: str, ram_mb: int,
                   timeout: float) -> list[str] | None:
    exe = shutil.which("systemd-run")
    if not exe:
        return None
    high = max(64, int(ram_mb * 1.25))
    hard = max(high + 32, int(ram_mb * 1.75))
    hard = min(hard, 1400)
    return [exe, "--user", "--scope", "--quiet", "--collect",
            f"--unit={unit}",
            "-p", f"MemoryHigh={high}M", "-p", f"MemoryMax={hard}M",
            "-p", "MemorySwapMax=64M", "-p", "CPUQuota=150%",
            "-p", "TasksMax=64",
            "-p", f"RuntimeMaxSec={int(timeout) + 5}",
            "--"] + argv


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    # Via sudo/SSH mancano runtime bus utente: ripristina solo se esiste.
    uid = os.getuid()
    runtime = Path(f"/run/user/{uid}")
    if runtime.is_dir():
        env.setdefault("XDG_RUNTIME_DIR", str(runtime))
        env.setdefault("DBUS_SESSION_BUS_ADDRESS",
                       f"unix:path={runtime}/bus")
    # Least privilege: niente segreti ereditati dal processo executor.
    for key in list(env):
        if re.search(r"(KEY|TOKEN|SECRET|PASSWORD|AUTH|CREDENTIAL)", key):
            del env[key]
    local_bin = str(Path.home() / ".local" / "bin")
    if local_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = local_bin + os.pathsep + env.get("PATH", "")
    return env


def _proc_tree(root_pid: int) -> list[int]:
    ppid: dict[int, int] = {}
    for p in Path("/proc").glob("[0-9]*/stat"):
        try:
            parts = p.read_text().rsplit(") ", 1)[-1].split()
            ppid[int(p.parent.name)] = int(parts[1])
        except Exception:
            continue
    out, frontier = [root_pid], [root_pid]
    while frontier:
        nxt = [pid for pid, parent in ppid.items() if parent in frontier]
        out.extend(nxt)
        frontier = nxt
    return out


def _pss_rss(pids: list[int]) -> tuple[float, float]:
    pss = rss = 0.0
    for pid in pids:
        try:
            text = Path(f"/proc/{pid}/smaps_rollup").read_text()
            for line in text.splitlines():
                if line.startswith("Pss:"):
                    pss += int(line.split()[1]) / 1024
                elif line.startswith("Rss:"):
                    rss += int(line.split()[1]) / 1024
        except Exception:
            continue
    return round(pss, 1), round(rss, 1)


def _cgroup_metrics(unit: str, env: dict[str, str]) -> dict[str, Any]:
    try:
        out = subprocess.run(
            ["systemctl", "--user", "show", "-p", "ControlGroup",
             "--value", unit], capture_output=True, text=True,
            timeout=3, env=env, check=False)
        cg = out.stdout.strip()
        if not cg:
            return {}
        base = Path("/sys/fs/cgroup") / cg.lstrip("/")
        metrics: dict[str, Any] = {"control_group": cg}
        for name, key in (("memory.current", "memory_current_mb"),
                          ("memory.peak", "memory_peak_mb")):
            try:
                metrics[key] = round(int((base / name).read_text()) / 1048576, 1)
            except Exception:
                pass
        try:
            metrics["memory_events"] = (base / "memory.events").read_text().strip()
        except Exception:
            pass
        try:
            metrics["cgroup_pids"] = [int(x) for x in
                                      (base / "cgroup.procs").read_text().split()]
        except Exception:
            pass
        return metrics
    except Exception:
        return {}


def _run_bounded(argv: list[str], *, timeout: float, unit: str,
                 ram_mb: int, use_scope: bool) -> dict[str, Any]:
    env = _child_env()
    scope_cmd = _scope_command(argv, unit, ram_mb, timeout) if use_scope else None
    cmd = scope_cmd or argv
    scope = "systemd-user-scope" if scope_cmd else "bounded-process-fallback"
    started = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, start_new_session=True)
    # Se scope non parte per bus assente, fallback una sola volta bounded.
    time.sleep(0.05)
    if scope_cmd and proc.poll() is not None and proc.returncode not in (0,):
        # Leggi eventuale errore scope senza consumare output lungo.
        try:
            out0, _ = proc.communicate(timeout=2)
        except Exception:
            out0 = b""
        if b"Failed to connect" in out0 or b"Failed to start" in out0:
            scope = "bounded-process-fallback(scope-unavailable)"
            proc = subprocess.Popen(argv, cwd=ROOT, env=env,
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT,
                                    start_new_session=True)
        else:
            return {"exit_code": proc.returncode, "outcome": "exit",
                    "output": out0[:OUTPUT_CAP].decode("utf-8", "replace"),
                    "truncated": len(out0) > OUTPUT_CAP, "scope": scope,
                    "pid": proc.pid, "latency_ms": (time.monotonic() - started) * 1000,
                    "pss_peak_mb": 0.0, "rss_peak_mb": 0.0,
                    "memory_peak_mb": None, "memory_events": None}
    assert proc.stdout is not None
    sel = selectors.DefaultSelector()
    sel.register(proc.stdout, selectors.EVENT_READ)
    buf = bytearray()
    truncated = False
    deadline = started + timeout
    pss_peak = rss_peak = 0.0
    cg: dict[str, Any] = {}
    timed_out = False
    while True:
        now = time.monotonic()
        if now >= deadline and proc.poll() is None:
            timed_out = True
            break
        events = sel.select(timeout=0.1)
        for key, _ in events:
            chunk = os.read(key.fd, 8192)
            if chunk:
                if len(buf) < OUTPUT_CAP:
                    buf.extend(chunk[: OUTPUT_CAP - len(buf)])
                    truncated = truncated or len(chunk) > OUTPUT_CAP
                else:
                    truncated = True
        pids = _proc_tree(proc.pid)
        if scope_cmd:
            cg_new = _cgroup_metrics(unit, env)
            if cg_new:
                cg = cg_new
                pids = sorted(set(pids) | set(cg.get("cgroup_pids", [])))
        pss, rss = _pss_rss(pids)
        pss_peak, rss_peak = max(pss_peak, pss), max(rss_peak, rss)
        if proc.poll() is not None:
            # Drena output residuo bounded.
            try:
                while True:
                    chunk = os.read(proc.stdout.fileno(), 8192)
                    if not chunk:
                        break
                    if len(buf) < OUTPUT_CAP:
                        buf.extend(chunk[: OUTPUT_CAP - len(buf)])
            except Exception:
                pass
            break
    if timed_out:
        if scope_cmd:
            subprocess.run(["systemctl", "--user", "kill",
                            "--signal=TERM", unit], env=env,
                           capture_output=True, timeout=5, check=False)
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except Exception:
            pass
        try:
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            if scope_cmd:
                subprocess.run(["systemctl", "--user", "kill",
                                "--signal=KILL", unit], env=env,
                               capture_output=True, timeout=5, check=False)
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
            proc.wait(timeout=5)
    else:
        proc.wait(timeout=5)
    sel.close()
    try:
        proc.stdout.close()
    except Exception:
        pass
    return {"exit_code": proc.returncode,
            "outcome": "timeout_outcome_unknown" if timed_out else "exit",
            "output": bytes(buf).decode("utf-8", "replace"),
            "truncated": truncated, "scope": scope, "pid": proc.pid,
            "latency_ms": round((time.monotonic() - started) * 1000, 1),
            "pss_peak_mb": pss_peak, "rss_peak_mb": rss_peak,
            "memory_peak_mb": cg.get("memory_peak_mb"),
            "memory_events": cg.get("memory_events"),
            "control_group": cg.get("control_group")}


def _ledger_unavailable(exc: Exception, ledger_path: Path | str) -> dict[str, Any]:
    path = Path(ledger_path).expanduser()
    return {
        "schema": "fangbridge.lazy-executor-status/2",
        "executor_state": "shadow", "decision": "deny",
        "executed": False, "degraded": True,
        "ledger": str(path), "ledger_accessible": False,
        "approved_state_dir": str(path.parent),
        "reason": f"state dir non accessibile in sandbox: {type(exc).__name__}",
        "remediation": "avvia CodeWhale con --add-dir "
                       f"{path.parent} (solo questa dir, ledger 600, "
                       "nessun segreto) oppure wrapper budget aggiornato",
        "outcomes": "UNKNOWN", "total_outcomes": None,
    }


def _policy_boundary(root: Path = ROOT) -> dict[str, Any]:
    """Hash policy + dirty protetti: admission non e' boundary da sola."""
    h = hashlib.sha256()
    for rel in PROTECTED_POLICY_PATHS:
        p = root / rel
        h.update(rel.encode())
        h.update(p.read_bytes() if p.exists() else b"<missing>")
    dirty: list[str] = []
    try:
        out = subprocess.run(
            ["git", "status", "--porcelain=v1", "--", *PROTECTED_POLICY_PATHS],
            cwd=root, capture_output=True, text=True, timeout=3, check=False)
        dirty = [ln[3:] for ln in out.stdout.splitlines() if len(ln) > 3]
    except Exception:
        dirty = ["UNKNOWN"]
    return {"policy_hash": "sha256:" + h.hexdigest()[:16],
            "protected_paths": list(PROTECTED_POLICY_PATHS),
            "protected_dirty": dirty,
            "boundary": "workspace-write puo editare policy: hook ask su "
                        "path protetti + diff operator prima promozione/push"}


def execute(component: str, *, query: str = "", arg: str = "",
            data_class: str = "internal", proposer: str = "user",
            timeout: float = 30.0, allow_heavy: bool = False,
            root: Path = ROOT, ledger_path: Path | str = DEFAULT_LEDGER,
            use_scope: bool = True, synthetic_ram_mb: int = 0,
            synthetic_sleep: float = 0.2) -> dict[str, Any]:
    """Esegue un componente ammesso, uno alla volta, poi unload/release."""
    timeout = max(1.0, min(float(timeout), 300.0))
    step = admission(component, data_class=data_class, proposer=proposer,
                     allow_heavy=allow_heavy, root=root,
                     synthetic_ram_mb=synthetic_ram_mb)
    try:
        ledger = ExecutorLedger(ledger_path)
    except (OSError, sqlite3.Error) as exc:
        return {**_ledger_unavailable(exc, ledger_path), **step,
                "decision": "deny", "executed": False}
    pre = snapshot()
    task_key = f"{component}:{data_class}:{query}:{arg}"
    try:
        if step["decision"] == "deny":
            ledger.record_outcome(
                task_hash=_hash(task_key), component=component,
                proposer=proposer, data_class=data_class, decision="deny",
                outcome="denied", exit_code=None, latency_ms=0,
                ram_declared_mb=int(step.get("ram_p95_mb") or step.get("ram_mb") or 0),
                scope="none", psi_pre=json.dumps(pre["psi_memory"]),
                swap_pre_mb=pre["swap_used_mb"], load_pre=pre["load1"],
                critical=False)
            return {"schema": "fangbridge.lazy-executor/1",
                    "executor_state": "shadow", **step, "executed": False}
        ram_mb = int(step.get("ram_p95_mb") or step.get("ram_mb") or 0)
        reserve = ledger.reserve(component, ram_mb, timeout,
                                 operator_gate=allow_heavy)
        if reserve["decision"] == "deny":
            ledger.record_outcome(
                task_hash=_hash(task_key), component=component,
                proposer=proposer, data_class=data_class, decision="deny",
                outcome="denied_reservation", exit_code=None, latency_ms=0,
                ram_declared_mb=ram_mb, scope="none",
                psi_pre=json.dumps(pre["psi_memory"]),
                swap_pre_mb=pre["swap_used_mb"], load_pre=pre["load1"],
                critical=False)
            return {"schema": "fangbridge.lazy-executor/1",
                    "executor_state": "shadow", **step, "decision": "deny",
                    "reasons": reserve["reasons"], "executed": False,
                    "reservation": reserve}
        rid = reserve["reservation_id"]
        unit = f"fang-lazy-{component}-{rid}.scope"
        try:
            argv = _argv(component, query=query, arg=arg,
                         data_class=data_class, root=root,
                         synthetic_ram_mb=synthetic_ram_mb,
                         synthetic_sleep=synthetic_sleep)
            result = _run_bounded(argv, timeout=timeout, unit=unit,
                                  ram_mb=max(ram_mb, 32),
                                  use_scope=use_scope)
            ledger.commit(rid, result.get("pid"))
        except Exception as exc:
            result = {"exit_code": None, "outcome": "spawn_error",
                      "output": f"{type(exc).__name__}: {exc}",
                      "truncated": False, "scope": "none", "pid": None,
                      "latency_ms": 0, "pss_peak_mb": 0.0,
                      "rss_peak_mb": 0.0, "memory_peak_mb": None,
                      "memory_events": None}
        finally:
            ledger.release(rid)
        post = snapshot()
        outcome = result["outcome"]
        if outcome == "exit":
            outcome = "ok" if result["exit_code"] == 0 else "exit_nonzero"
        peak = result.get("memory_peak_mb") or result.get("pss_peak_mb")
        ledger.record_outcome(
            task_hash=_hash(task_key), component=component,
            proposer=proposer, data_class=data_class,
            decision=step["decision"], outcome=outcome,
            exit_code=result["exit_code"], latency_ms=result["latency_ms"],
            ram_declared_mb=ram_mb, ram_peak_mb=peak,
            pss_peak_mb=result["pss_peak_mb"],
            rss_peak_mb=result["rss_peak_mb"], scope=result["scope"],
            psi_pre=json.dumps(pre["psi_memory"]),
            psi_post=json.dumps(post["psi_memory"]),
            swap_pre_mb=pre["swap_used_mb"], swap_post_mb=post["swap_used_mb"],
            load_pre=pre["load1"], load_post=post["load1"],
            memory_peak_mb=result.get("memory_peak_mb"),
            memory_events=result.get("memory_events"),
            critical=outcome == "timeout_outcome_unknown")
        return {"schema": "fangbridge.lazy-executor/1",
                "executor_state": "shadow", **step, "executed": True,
                "reservation_id": rid, "reservation_released": True,
                "unit": unit if result["scope"].startswith("systemd") else None,
                "exit_code": result["exit_code"], "outcome": outcome,
                "latency_ms": result["latency_ms"],
                "pss_peak_mb": result["pss_peak_mb"],
                "rss_peak_mb": result["rss_peak_mb"],
                "memory_peak_mb": result.get("memory_peak_mb"),
                "memory_events": result.get("memory_events"),
                "scope": result["scope"],
                "psi_pre": pre["psi_memory"], "psi_post": post["psi_memory"],
                "swap_pre_mb": pre["swap_used_mb"],
                "swap_post_mb": post["swap_used_mb"],
                "load_pre": pre["load1"], "load_post": post["load1"],
                "output_truncated": result["truncated"],
                "output": result["output"][:DISPLAY_CAP],
                "unload": "processo terminato/reaped, reservation released, "
                          "nessun residente, nessun retry automatico"}
    finally:
        ledger.close()


def status(ledger_path: Path | str = DEFAULT_LEDGER,
           root: Path = ROOT) -> dict[str, Any]:
    try:
        ledger = ExecutorLedger(ledger_path)
    except (OSError, sqlite3.Error) as exc:
        return {**_ledger_unavailable(exc, ledger_path),
                "allowlist": sorted(ALLOWLIST),
                "ram_budget": dynamic_budget(),
                "policy_boundary": _policy_boundary(root)}
    try:
        return {"schema": "fangbridge.lazy-executor-status/2",
                "executor_state": "shadow", "allowlist": sorted(ALLOWLIST),
                "approved_state_dir": str(Path(ledger_path).expanduser().parent),
                "ledger_accessible": True, "degraded": False,
                "ram_budget": dynamic_budget(), "ledger": ledger.summary(),
                "policy_boundary": _policy_boundary(root)}
    finally:
        ledger.close()
