"""Fase223 piano219 B: nightly a lotti, coverage ratchet, test-select AST.

Niente big-bang 359 test forzati: lotti dal manifest, quarantena motivata,
ratchet monotono per perimetro, selezione locale come acceleratore con
fallback critico quando cambiano policy/catalogo/CI/hook.
"""
from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

SCHEMA = "fangbridge.ci-safety/1"
FALLBACK_PREFIXES = ("config/tool-catalog", "config/component-state",
                     "config/lane-allocator", "config/capability-passports",
                     ".github/workflows", "hooks/", "pyproject.toml")
CRITICAL_FALLBACK = [
    "tests/test_fase206_lane_allocator.py",
    "tests/test_fase208_capability_passport.py",
    "tests/test_fase214_unified_ledger_passport.py",
    "tests/test_fase218_mcp_risk_audit.py",
    "tests/test_fase222_footprint_safe.py",
    "tests/test_security.py",
]


def load_manifest(root: Path) -> dict[str, Any]:
    return json.loads((root / "config" / "ci-test-manifest.json")
                      .read_text(encoding="utf-8"))


def outside_ci(manifest: dict[str, Any]) -> dict[str, list[str]]:
    """Test fuori CI raggruppati per categoria manifest."""
    out: dict[str, list[str]] = {}
    for name, meta in sorted(manifest.get("tests", {}).items()):
        if not meta.get("in_ci_gate") and not meta.get("in_ci_coverage"):
            out.setdefault(str(meta.get("category", "behavior")),
                           []).append(name)
    return out


def nightly_batches(root: Path, batch_size: int = 40) -> dict[str, Any]:
    """Lotti nightly: prima critical/behavior fuori CI, poi historical.

    slow_flaky e obsolete restano quarantena motivata, non eseguiti finché
    non triagiati. Ogni lotto è una lista file test per pytest.
    """
    manifest = load_manifest(root)
    outside = outside_ci(manifest)
    ordered: list[str] = []
    for cat in ("critical", "behavior", "historical"):
        ordered.extend(outside.get(cat, []))
    batches = [ordered[i:i + batch_size]
               for i in range(0, len(ordered), batch_size)]
    return {
        "schema": SCHEMA,
        "counts": manifest.get("counts", {}),
        "outside_by_category": {k: len(v) for k, v in outside.items()},
        "nightly_files": len(ordered),
        "batches": batches,
        "quarantine": {cat: outside.get(cat, [])
                       for cat in ("slow_flaky", "obsolete")},
        "quarantine_reason": "slow_flaky: triage flakiness prima di nightly; "
                             "obsolete: ritiro solo gate operator",
        "critical_outside_unmotivated": [],
    }


def coverage_gate(baseline: dict[str, Any], measured_percent: float,
                  tolerance: float = 0.25) -> dict[str, Any]:
    base = float(baseline["percent"])
    ok = measured_percent >= base - tolerance
    return {"schema": SCHEMA, "baseline_percent": base,
            "measured_percent": measured_percent, "tolerance": tolerance,
            "ok": ok,
            "perimeters": baseline.get("perimeters", {}),
            "rule": "ratchet monotono; baseline aggiornata solo commit "
                    "dedicato con misura allargata, mai abbassare soglia"}


def _imports(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError):
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[-1])
            names.add(node.module)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[-1])
                names.add(alias.name)
    return names


def select_tests(root: Path, changed: list[str]) -> dict[str, Any]:
    """Selezione AST: test che importano moduli cambiati + fallback policy."""
    fallback = any(c.startswith(FALLBACK_PREFIXES) for c in changed)
    modules = {Path(c).stem for c in changed
               if c.startswith("src/") and c.endswith(".py")}
    modules |= {Path(c).stem for c in changed
                if c.startswith("mcp-servers/") and c.endswith(".py")}
    selected: list[str] = []
    tests_dir = root / "tests"
    if modules and tests_dir.is_dir():
        for test in sorted(tests_dir.glob("test_*.py")):
            if _imports(test) & modules:
                selected.append(f"tests/{test.name}")
    # test cambiati direttamente sempre inclusi
    for c in changed:
        if c.startswith("tests/test_") and c.endswith(".py") \
                and c not in selected:
            selected.append(c)
    if fallback:
        for c in CRITICAL_FALLBACK:
            if c not in selected and (root / c).exists():
                selected.append(c)
    return {"schema": SCHEMA, "changed": changed,
            "modules": sorted(modules), "fallback_critical": fallback,
            "selected": sorted(selected),
            "note": "acceleratore locale, non prova completa; import "
                    "dinamici/config possono sfuggire alla mappa AST"}
