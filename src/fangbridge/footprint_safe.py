"""Fase222 piano219 Fase A: footprint PSS per confini + safe-mode read-only.

Misura, non stima: PSS da smaps_rollup (pagine condivise ripartite),
confini espliciti (residente FangBridge / CodeWhale+core / on-demand /
desktop), scenari ripetibili senza rete e drill safe-mode cronometrato.
Safe mode = meno superficie, non meno sicurezza: data-class, divieto
segreti e gate push/spesa restano attivi; executor/provider/web/meta-router
MCP/promozioni sono fuori dal percorso di recupero.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

SCHEMA = "fangbridge.footprint-safe/1"
RESIDENT_BUDGET_MIB = 150.0
RESIDENT_BUDGET_MODE = "observable"  # operator 2026-12-28: avvisa, non blocca

# Ordine conta: on-demand prima del residente generico, desktop per ultimo
# solo se nessun marcatore FangBridge/CodeWhale è presente.
_ON_DEMAND = ("lazy-executor", "lazy_executor", "playwright", "serena",
              "kokoro", "dsh", "ollama", "llama")
_CODEWHALE = ("codewhale", "codebase-memory", "codebase_memory",
              "fangbridge-contract", "engram")
_FANGBRIDGE = ("fangbridge", "mcp-servers", "fang-", ".deepseek/scripts",
               ".deepseek/src")
_DESKTOP = ("chrome", "chromium", "gnome-shell", "firefox", "kdeconnect",
            "tailscaled", "systemd", "pipewire", "wireplumber")


def classify_process(cmdline: str) -> str:
    """Confine di un processo dalla cmdline (euristica dichiarata)."""
    c = cmdline.lower()
    if any(m in c for m in _ON_DEMAND):
        return "on_demand"
    if any(m in c for m in _CODEWHALE):
        return "codewhale_core"
    if any(m in c for m in _FANGBRIDGE):
        return "fangbridge_resident"
    if any(m in c for m in _DESKTOP):
        return "desktop_other"
    return "other"


def pss_kib(pid: int, proc_root: Path = Path("/proc")) -> int | None:
    try:
        for line in (proc_root / str(pid) / "smaps_rollup").read_text(
                errors="replace").splitlines():
            if line.startswith("Pss:"):
                return int(line.split()[1])
    except (OSError, ValueError, IndexError):
        return None
    return None


def _cmdline(pid: int, proc_root: Path) -> str:
    try:
        raw = (proc_root / str(pid) / "cmdline").read_bytes()
    except OSError:
        return ""
    return raw.replace(b"\0", b" ").decode("utf-8", "replace").strip()


def meminfo(proc_root: Path = Path("/proc")) -> dict[str, int]:
    out: dict[str, int] = {}
    try:
        for line in (proc_root / "meminfo").read_text(errors="replace").splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0].rstrip(":") in (
                    "MemTotal", "MemAvailable", "SwapTotal", "SwapFree",
                    "Cached"):
                out[parts[0].rstrip(":").lower() + "_kib"] = int(parts[1])
    except (OSError, ValueError):
        pass
    return out


def pressure_memory(proc_root: Path = Path("/proc")) -> dict[str, str]:
    out: dict[str, str] = {}
    try:
        for line in (proc_root / "pressure" / "memory").read_text(
                errors="replace").splitlines():
            parts = line.split()
            if parts:
                out[parts[0]] = " ".join(parts[1:])
    except OSError:
        pass
    return out


def budget_evaluation(resident_mib: float,
                      plus_core_mib: float | None = None) -> dict[str, Any]:
    """Budget residente 150 MiB osservabile (operator 2026-12-28).

    Superamento = alert nel record/KPI, mai blocco, kill o declassamento
    automatico. Bloccante solo con nuova decisione operator dopo misura
    CodeWhale TUI+core MCP in sessione reale.
    """
    over = resident_mib > RESIDENT_BUDGET_MIB
    return {
        "limit_mib": RESIDENT_BUDGET_MIB,
        "mode": RESIDENT_BUDGET_MODE,
        "blocking": False,
        "approved_by": "operator",
        "approved_at": "2026-12-28",
        "resident_mib": round(resident_mib, 2),
        "plus_core_mib": (round(plus_core_mib, 2)
                          if plus_core_mib is not None else None),
        "headroom_mib": round(RESIDENT_BUDGET_MIB - resident_mib, 2),
        "status": "alert_over_budget" if over else "within_budget",
        "action": ("alert operator/KPI; nessuna azione automatica"
                   if over else "nessuna"),
    }


def snapshot(proc_root: Path = Path("/proc"),
             include_other: bool = False) -> dict[str, Any]:
    """PSS per confine; esclude sé stesso. `other` solo su richiesta."""
    me = os.getpid()
    rows: list[dict[str, Any]] = []
    totals: dict[str, int] = {}
    try:
        entries = sorted(proc_root.iterdir(), key=lambda p: p.name)
    except OSError:
        entries = []
    for entry in entries:
        if not entry.name.isdigit() or int(entry.name) == me:
            continue
        cmd = _cmdline(int(entry.name), proc_root)
        if not cmd:
            continue
        boundary = classify_process(cmd)
        if boundary == "other" and not include_other:
            continue
        pss = pss_kib(int(entry.name), proc_root)
        if pss is None:
            continue
        rows.append({"pid": int(entry.name), "boundary": boundary,
                     "pss_mib": round(pss / 1024, 2),
                     "cmd": cmd[:160]})
        totals[boundary] = totals.get(boundary, 0) + pss
    rows.sort(key=lambda r: -r["pss_mib"])
    return {
        "schema": SCHEMA,
        "ts": int(time.time()),
        "pss_mib_by_boundary": {k: round(v / 1024, 2)
                                for k, v in sorted(totals.items())},
        "fangbridge_plus_core_mib": round(
            (totals.get("fangbridge_resident", 0)
             + totals.get("codewhale_core", 0)) / 1024, 2),
        "budget": budget_evaluation(
            totals.get("fangbridge_resident", 0) / 1024,
            (totals.get("fangbridge_resident", 0)
             + totals.get("codewhale_core", 0)) / 1024),
        "processes": rows[:40],
        "meminfo": meminfo(proc_root),
        "pressure_memory": pressure_memory(proc_root),
        "note": "PSS smaps_rollup; confine euristico da cmdline; "
                "budget 150MiB osservabile operator 2026-12-28: alert, non blocco",
    }


def _run(root: Path, argv: list[str], timeout: float = 20.0) -> dict[str, Any]:
    t0 = time.monotonic()
    try:
        proc = subprocess.run(argv, cwd=root, capture_output=True, text=True,
                              timeout=timeout, check=False)
        return {"argv": argv[1:], "exit": proc.returncode,
                "ms": round((time.monotonic() - t0) * 1000, 1),
                "stdout_bytes": len(proc.stdout.encode()),
                "stderr_tail": proc.stderr[-200:]}
    except subprocess.TimeoutExpired:
        return {"argv": argv[1:], "exit": None, "timeout_s": timeout,
                "ms": round((time.monotonic() - t0) * 1000, 1)}


def scenarios(root: Path) -> dict[str, Any]:
    """Scenari ripetibili zero-rete: idle, discovery cache/no-cache, lane."""
    py = sys.executable
    steps = {
        "atlas_search_cache": [py, "scripts/fang-capability", "search",
                               "memoria", "--limit", "3"],
        "atlas_search_no_cache": [py, "scripts/fang-capability", "search",
                                  "memoria", "--limit", "3", "--no-cache"],
        "lane_plan_internal": [py, "scripts/fang-lane", "plan",
                               "--data-class", "internal",
                               "discovery complessa tool MCP shadow"],
        "lane_plan_public": [py, "scripts/fang-lane", "plan",
                             "--data-class", "public",
                             "verifica matematica pubblica"],
    }
    out: dict[str, Any] = {"schema": SCHEMA, "idle": snapshot(),
                           "steps": {}}
    for name, argv in steps.items():
        result = _run(root, argv)
        result["pss_after_mib"] = snapshot()["pss_mib_by_boundary"]
        out["steps"][name] = result
    out["ok"] = all(s["exit"] == 0 for s in out["steps"].values())
    return out


def safe_mode_plan() -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "mode": "read_only_recovery",
        "allowed": ["fang-capability list/search/show --no-cache",
                    "fang-lane plan/status (senza --record)",
                    "fang-ledger summary/dashboard (lettura)",
                    "fang-footprint snapshot",
                    "Engram/FTS5 sola lettura",
                    "CodeWhale core-lite separato per editing"],
        "disabled": ["lazy executor", "provider free/web", "meta-router MCP",
                     "hook non essenziali", "promozioni/attivazioni",
                     "scritture catalogo/config"],
        "invariants": ["SECRET mai web/free/modello",
                       "INTERNAL mai free/web",
                       "gate operator push/spesa/registrazioni invariati",
                       "nessuna disattivazione data-class"],
        "exit": "chiudi safe mode e riavvia percorso normale core-lite; "
                "nessuno stato da ripristinare (read-only)",
        "mttr_target_s": 60,
    }


def safe_mode_drill(root: Path, budget_s: float = 60.0) -> dict[str, Any]:
    """Drill cronometrato: percorso recupero read-only end-to-end."""
    py = sys.executable
    steps = [
        [py, "scripts/fang-capability", "status", "--no-cache"],
        [py, "scripts/fang-capability", "search", "memoria",
         "--limit", "3", "--no-cache"],
        [py, "scripts/fang-lane", "status"],
        [py, "scripts/fang-lane", "plan", "--data-class", "internal",
         "stato repo locale"],
        [py, "scripts/fang-ledger", "summary"],
    ]
    t0 = time.monotonic()
    results = [_run(root, argv, timeout=25.0) for argv in steps]
    elapsed = time.monotonic() - t0
    return {
        "schema": SCHEMA,
        "plan": safe_mode_plan(),
        "steps": results,
        "elapsed_s": round(elapsed, 3),
        "budget_s": budget_s,
        "ok": elapsed <= budget_s and all(r["exit"] == 0 for r in results),
        "pss_mib_by_boundary": snapshot()["pss_mib_by_boundary"],
    }


def baseline_record(root: Path) -> dict[str, Any]:
    """Record baseline da salvare fuori repo o in config dopo gate operator."""
    snap = snapshot()
    return {"schema": SCHEMA, "date": time.strftime("%Y-%m-%d"),
            "host_boundary_note": "misura locale; budget 150MiB osservabile operator",
            "budget": snap["budget"],
            "idle_pss_mib_by_boundary": snap["pss_mib_by_boundary"],
            "fangbridge_plus_core_mib": snap["fangbridge_plus_core_mib"],
            "meminfo": snap["meminfo"],
            "pressure_memory": snap["pressure_memory"]}


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(snapshot(), indent=2))
