"""Fasi224-226 piano219 C/D/E: superficie frozen, KPI ledger, docs vivi.

Frozen congela manutenzione, non scopribilità. One-in-one-out solo per
superficie residente/default/schema/hook/dipendenza. KPI decisionali da
ledger unico + manifest + baseline. Docs: 6 vivi + indice fasi, archive
fisico solo dopo link-check e gate operator.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path
from typing import Any

SCHEMA = "fangbridge.governance/1"
RESIDENT_IDS = {"core-lite", "engram-core", "codebase-memory",
                "fangbridge-contract", "budget-policy", "discoverability",
                "capability-atlas", "lane-allocator", "unified-ledger",
                "footprint-safe"}
LIVING_DOCS = ["README.md", "docs/RUNBOOK.md", "docs/ARCHITECTURE.md",
               "docs/SECURITY-DATA-CLASS.md", "docs/CATALOG-STATUS.md",
               "docs/TROUBLESHOOTING.md"]


def _json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def surface(root: Path) -> dict[str, Any]:
    catalog = _json(root / "config" / "tool-catalog.json", {"entries": []})
    tiers: dict[str, list[str]] = {"resident_daily": [], "warm_optin": [],
                                   "frozen_maintenance": [],
                                   "blocked_excluded": []}
    for entry in catalog.get("entries", []):
        eid, state = str(entry.get("id", "")), str(entry.get("state", ""))
        if state in ("blocked", "excluded"):
            tiers["blocked_excluded"].append(eid)
        elif eid in RESIDENT_IDS or state == "live":
            tiers["resident_daily"].append(eid)
        elif state in ("shadow", "opt_in"):
            tiers["warm_optin"].append(eid)
        else:
            tiers["frozen_maintenance"].append(eid)
    return {
        "schema": SCHEMA,
        "counts": {k: len(v) for k, v in tiers.items()},
        "tiers": {k: sorted(v) for k, v in tiers.items()},
        "one_in_one_out_scope": ["processo residente", "schema core",
                                 "default live", "hook sempre attivo",
                                 "dipendenza default"],
        "frozen_rule": "congela manutenzione/docs/promozione, non "
                       "scopribilità Atlas; riattivazione singola con "
                       "motivo/review; leak/security scan restano",
        "shadow_budget_rule": "celle in valutazione attiva + passport stale "
                              "+ review scadute; niente tetto rigido 1/fase",
    }


def kpi(root: Path) -> dict[str, Any]:
    manifest = _json(root / "config" / "ci-test-manifest.json", {})
    baseline = _json(root / "config" / "baseline-host.json", {})
    surf = surface(root)
    ledger: dict[str, Any] = {"available": False}
    db = Path.home() / ".local" / "state" / "fangbridge" / \
        "unified-ledger.sqlite3"
    if db.exists():
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            total = con.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            by_kind = dict(con.execute(
                "SELECT kind, COUNT(*) FROM events GROUP BY kind").fetchall())
            critical = con.execute(
                "SELECT COUNT(*) FROM events WHERE critical=1").fetchone()[0]
            con.close()
            ledger = {"available": True, "total_events": total,
                      "by_kind": by_kind, "critical": critical}
        except sqlite3.Error as exc:
            ledger = {"available": False, "error": type(exc).__name__}
    return {
        "schema": SCHEMA,
        "surface_counts": surf["counts"],
        "ci_manifest_counts": manifest.get("counts", {}),
        "footprint_baseline": {
            "idle_pss_mib_by_boundary":
                baseline.get("idle_pss_mib_by_boundary", {}),
            "safe_mode_drill_s": baseline.get("safe_mode_drill_s"),
            "budget_observable": baseline.get("budget_observable", {})},
        "ledger": ledger,
        "decisions_required": [
            "budget residente 150MiB osservabile operator: alert se superato, bloccante solo nuova decisione",
            "celle promosse: run reali Fase227 registrati; declassa se inutilizzate/regressive a review",
            "nightly failure: fix/quarantena/obsoleto gate operator",
            "docs archive fisico: solo dopo link-check + gate operator"],
        "rule": "KPI senza decisione collegata e archivio, non cruscotto",
    }


def docs_index(root: Path) -> dict[str, Any]:
    docs = sorted(p.name for p in (root / "docs").glob("*.md"))
    living = {name: (root / name).exists() for name in LIVING_DOCS}
    return {"schema": SCHEMA, "living_docs": living,
            "phase_docs_count": len(docs), "phase_docs": docs,
            "archive_rule": "classifica prima, archive fisico solo "
                            "link-check ok + gate operator"}


def link_check(root: Path) -> dict[str, Any]:
    """Link markdown relativi nei docs vivi: target deve esistere."""
    broken: list[str] = []
    checked = 0
    for name in LIVING_DOCS:
        path = root / name
        if not path.exists():
            continue
        for target in re.findall(r"\]\(([^)]+)\)",
                                 path.read_text(encoding="utf-8",
                                                errors="replace")):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            checked += 1
            rel = target.split("#")[0]
            if rel and not (path.parent / rel).resolve().exists() \
                    and not (root / rel).exists():
                broken.append(f"{name} -> {target}")
    return {"schema": SCHEMA, "checked": checked, "broken": broken,
            "ok": not broken}
