"""Fase136 — RAM manager shadow: admission dinamica, niente daemon.

Gate fisso 250MB e' corretto per residente/default, sbagliato come tetto
assoluto one-shot: CodeWhale core-lite stesso supera 250MB RSS albero.
Qui il budget aggiuntivo deriva da MemAvailable, riserva sistema/desktop,
PSI memory, swap/zram e concorrenza. Dry-run: non uccide, non droppa cache,
non cambia cgroup/systemd/power. Enforcement futuro: systemd-run scope
MemoryHigh/MemoryMax + bounded runner R2, solo dopo outcome/gate operator.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

RESIDENT_CORE_CAP_MB = 750
SINGLE_TOOL_HARD_CAP_MB = 1400
XHEAVY_GATE_MB = 900


def _meminfo() -> dict[str, int]:
    out: dict[str, int] = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                parts = v.split()
                if parts and parts[0].isdigit():
                    out[k] = int(parts[0]) // 1024
    except Exception:
        pass
    return out


def _pressure() -> dict[str, float]:
    out = {"some_avg10": 0.0, "full_avg10": 0.0,
           "some_avg60": 0.0, "full_avg60": 0.0}
    try:
        for line in Path("/proc/pressure/memory").read_text().splitlines():
            kind = line.split()[0]
            for tok in line.split()[1:]:
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    if k in ("avg10", "avg60"):
                        out[f"{kind}_{k}"] = float(v)
    except Exception:
        pass
    return out


def snapshot() -> dict[str, Any]:
    m = _meminfo()
    total = m.get("MemTotal", 0)
    available = m.get("MemAvailable", 0)
    swap_total = m.get("SwapTotal", 0)
    swap_free = m.get("SwapFree", 0)
    return {
        "total_mb": total, "available_mb": available,
        "free_mb": m.get("MemFree", 0), "cached_mb": m.get("Cached", 0),
        "buffers_mb": m.get("Buffers", 0), "shmem_mb": m.get("Shmem", 0),
        "swap_total_mb": swap_total, "swap_used_mb": swap_total - swap_free,
        "load1": round(os.getloadavg()[0], 2) if hasattr(os, "getloadavg") else None,
        "psi_memory": _pressure(),
        "note": "MemAvailable include cache reclaimable; RSS sovrastima "
                "shared pages, PSS e' metrica processo preferita",
    }


def dynamic_budget(snap: dict[str, Any] | None = None) -> dict[str, Any]:
    s = snap or snapshot()
    total = int(s.get("total_mb") or 0)
    available = int(s.get("available_mb") or 0)
    reserve = max(512, int(total * 0.18)) if total else 512
    psi = s.get("psi_memory") or {}
    some10 = float(psi.get("some_avg10") or 0)
    full10 = float(psi.get("full_avg10") or 0)
    swap_used = int(s.get("swap_used_mb") or 0)
    raw = available - reserve
    penalties: list[str] = []
    if some10 > 5 or full10 > 1:
        raw = min(raw, 250)
        penalties.append(f"PSI memory alta some10={some10} full10={full10}: "
                         "solo light/medium")
    elif some10 > 1 or full10 > 0.2:
        raw = int(raw * 0.6)
        penalties.append(f"PSI memory media some10={some10} full10={full10}: "
                         "budget x0.6")
    if swap_used > 1024:
        raw = min(raw, 350)
        penalties.append(f"swap usato {swap_used}MB: niente heavy, evita thrashing")
    cap = max(0, min(SINGLE_TOOL_HARD_CAP_MB, raw))
    return {
        "schema": "fangbridge.ram-budget/1", "snapshot": s,
        "reserve_mb": reserve, "additional_cap_mb": cap,
        "resident_core_cap_mb": RESIDENT_CORE_CAP_MB,
        "single_tool_hard_cap_mb": SINGLE_TOOL_HARD_CAP_MB,
        "xheavy_gate_mb": XHEAVY_GATE_MB,
        "concurrency": {"light_le_80mb": 3, "medium_le_250mb": 2,
                        "heavy_gt_250mb": 1},
        "penalties": penalties,
        "policy": "resident/default stretto; one-shot lazy puo' usare "
                  "budget dinamico uno alla volta con timeout/reap/outcome",
    }


def ram_class(ram_mb: int) -> str:
    if ram_mb <= 80:
        return "light"
    if ram_mb <= 250:
        return "medium"
    if ram_mb <= 700:
        return "heavy"
    return "xheavy"


def admit_ram(ram_mb: int, *, used_mb: int = 0, heavy_running: int = 0,
              snap: dict[str, Any] | None = None,
              operator_gate: bool = False) -> dict[str, Any]:
    budget = dynamic_budget(snap)
    cap = int(budget["additional_cap_mb"])
    cls = ram_class(ram_mb)
    reasons: list[str] = []
    if ram_mb > SINGLE_TOOL_HARD_CAP_MB:
        reasons.append(f"RAM {ram_mb}MB > hard cap {SINGLE_TOOL_HARD_CAP_MB}MB")
    if used_mb + ram_mb > cap:
        reasons.append(f"RAM piano {used_mb}+{ram_mb}MB > budget dinamico {cap}MB "
                       f"(available-reserve/PSI/swap)")
    if cls in ("heavy", "xheavy") and heavy_running >= 1:
        reasons.append("heavy gia' in esecuzione: uno alla volta")
    if ram_mb > XHEAVY_GATE_MB and not operator_gate:
        reasons.append(f"xheavy >{XHEAVY_GATE_MB}MB: gate operator esplicito")
    return {"ram_mb": ram_mb, "ram_class": cls, "decision": "deny" if reasons else "admit",
            "reasons": reasons or [f"entro budget dinamico {cap}MB, classe {cls}"],
            "budget": budget,
            "enforcement_future": "systemd-run --scope MemoryHigh/MemoryMax + "
                                  "bounded runner timeout/TERM/KILL/reap; "
                                  "shadow ora, nessun kill/cache-drop"}
