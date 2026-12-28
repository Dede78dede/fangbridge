"""Fase152 — ACI ridotto shadow, Plan/Act opt-in, Git proposal.

Tre pattern utili da doc151, in forma FangBridge personale:
- ACI: feedback limitato view<=100/search<=50/edit-check su copia con
  lint-guard; mai scrive l'originale, mai alias skill.
- Plan/Act: piano strutturato JSON validato; ready_to_act solo con
  ok esplicito operator nel piano. Nessun daemon/UI/secondo stato:
  il file piano e' l'artefatto, Plan nativo CodeWhale resta il confine.
- Git proposal: diff stat + messaggio suggerito + checklist fine task;
  mai auto-commit/merge/push, gate operator separati.

Nessuna rete, nessun segreto letto: file sensibili per nome rifiutati
in view/search/edit-check. Outcome/A-B: misure offline deterministiche
in ab_offline(); promozione solo outcome reali e gate operator.
"""
from __future__ import annotations

import ast
import difflib
import json
import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
VIEW_MAX_LINES = 100
SEARCH_MAX_HITS = 50
LINE_MAX_CHARS = 240
SENSITIVE_NAME = re.compile(
    r"(^\.env($|\.)|secret|credential|token|\.pem$|\.key$|id_rsa|"
    r"pinning|local-network-monitor|password)", re.IGNORECASE)
SKIP_DIRS = {".git", "__pycache__", ".venv", "node_modules", ".mypy_cache"}


def _sensitive(path: Path) -> bool:
    return bool(SENSITIVE_NAME.search(path.name))


def view_file(path: Path, start: int = 1,
              lines: int = VIEW_MAX_LINES) -> dict[str, Any]:
    """Vista limitata max100 righe numerate (ACI feedback cap)."""
    if _sensitive(path):
        return {"ok": False, "error": "file sensibile per nome: rifiutato"}
    if not path.is_file():
        return {"ok": False, "error": "file assente"}
    text = path.read_text(encoding="utf-8", errors="replace").splitlines()
    lines = max(1, min(lines, VIEW_MAX_LINES))
    start = max(1, start)
    chunk = text[start - 1:start - 1 + lines]
    return {
        "ok": True, "path": str(path), "start": start,
        "shown": len(chunk), "total_lines": len(text),
        "truncated": start - 1 + len(chunk) < len(text),
        "lines": [f"{start + i}: {line[:LINE_MAX_CHARS]}"
                  for i, line in enumerate(chunk)],
    }


def search(pattern: str, root: Path = ROOT,
           max_hits: int = SEARCH_MAX_HITS) -> dict[str, Any]:
    """Search letterale cap50 hit, salta dir pesanti e file sensibili."""
    max_hits = max(1, min(max_hits, SEARCH_MAX_HITS))
    hits: list[dict[str, Any]] = []
    scanned = 0
    for path in sorted(root.rglob("*")):
        if len(hits) >= max_hits:
            break
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or _sensitive(path):
            continue
        if path.suffix not in (".py", ".md", ".json", ".toml", ".txt",
                               ".yml", ".yaml", ".sh", ""):
            continue
        try:
            lines = path.read_text(encoding="utf-8",
                                   errors="strict").splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        for number, line in enumerate(lines, 1):
            if pattern in line:
                hits.append({"path": str(path.relative_to(root)),
                             "line": number,
                             "text": line.strip()[:LINE_MAX_CHARS]})
                if len(hits) >= max_hits:
                    break
    return {"ok": True, "pattern": pattern, "hits": hits,
            "hit_count": len(hits), "cap": max_hits,
            "capped": len(hits) >= max_hits, "files_scanned": scanned}


def _lint(name: str, text: str) -> list[str]:
    errors: list[str] = []
    suffix = Path(name).suffix
    try:
        if suffix == ".py":
            ast.parse(text)
        elif suffix == ".json":
            json.loads(text)
        elif suffix == ".toml":
            tomllib.loads(text)
    except (SyntaxError, ValueError) as exc:
        errors.append(f"lint {suffix}: {exc}")
    if "\t" in text and suffix == ".py":
        errors.append("lint .py: tab presenti")
    return errors


def edit_check(path: Path, old: str, new: str) -> dict[str, Any]:
    """Edit su copia in memoria + lint-guard; originale mai scritto."""
    if _sensitive(path):
        return {"ok": False, "error": "file sensibile per nome: rifiutato",
                "applied": False}
    if not path.is_file():
        return {"ok": False, "error": "file assente", "applied": False}
    original = path.read_text(encoding="utf-8", errors="replace")
    occurrences = original.count(old)
    if occurrences != 1:
        return {"ok": False, "applied": False,
                "error": f"old presente {occurrences} volte, serve 1"}
    candidate = original.replace(old, new, 1)
    errors = _lint(path.name, candidate)
    diff = list(difflib.unified_diff(
        original.splitlines(), candidate.splitlines(),
        fromfile=str(path), tofile=str(path) + " (copia)", lineterm=""))
    return {"ok": not errors, "applied": False, "lint_errors": errors,
            "diff_lines": len(diff), "diff_preview": diff[:40],
            "note": "copia verificata; applicare con edit nativo dopo ok"}


PLAN_REQUIRED = ("title", "objective", "data_class", "steps", "risks",
                 "approval")
STEP_REQUIRED = ("id", "action", "files", "verify", "rollback")


def plan_template(title: str = "") -> dict[str, Any]:
    return {
        "schema": "fangbridge.plan-act/1", "title": title,
        "objective": "", "data_class": "internal",
        "steps": [{"id": 1, "action": "", "files": [],
                   "verify": "", "rollback": ""}],
        "risks": [], "approval": {"operator_ok": False, "note": ""},
    }


def validate_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """Piano strutturato: ready_to_act solo se valido + ok operator."""
    errors: list[str] = []
    for key in PLAN_REQUIRED:
        if key not in plan:
            errors.append(f"manca {key}")
    if plan.get("data_class") not in ("public", "internal", "secret"):
        errors.append("data_class non valida")
    steps = plan.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append("steps vuoto")
        steps = []
    for step in steps:
        if not isinstance(step, dict):
            errors.append("step non oggetto")
            continue
        for key in STEP_REQUIRED:
            if key not in step or step[key] in ("", [], None):
                errors.append(f"step {step.get('id')}: manca {key}")
    approval = plan.get("approval") or {}
    operator_ok = approval.get("operator_ok") is True
    return {"ok": not errors, "errors": errors,
            "operator_ok": operator_ok,
            "ready_to_act": not errors and operator_ok,
            "gate": "Plan nativo read-only finche' ready_to_act=false"}


def _git(root: Path, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=root, capture_output=True,
                         text=True, timeout=10, check=False)
    return out.stdout.rstrip("\n")


def git_proposal(root: Path = ROOT) -> dict[str, Any]:
    """Proposta commit assistita: mai auto-commit/merge/push."""
    status = _git(root, "status", "--porcelain=v1", "-uall")
    entries = [line for line in status.splitlines() if line]
    files = [line[3:] for line in entries]
    pinning = [f for f in files if "pinning" in f or "local-network-monitor" in f]
    sensitive = [f for f in files if _sensitive(Path(f))]
    committable = [f for f in files
                   if f not in pinning and f not in sensitive]
    areas = sorted({f.split("/")[0] for f in committable})
    message = ("Fase152: aggiorna " + ", ".join(areas[:4])
               if committable else "nessuna modifica committabile")
    return {
        "ok": True, "auto_commit": False, "auto_push": False,
        "head": _git(root, "rev-parse", "--short", "HEAD"),
        "changed_files": files, "committable": committable,
        "excluded_pinning": pinning, "excluded_sensitive": sensitive,
        "diff_stat": _git(root, "diff", "--stat").splitlines()[-5:],
        "suggested_message": message,
        "checklist": [
            "test pertinenti verdi", "cohesion/discover findings[]",
            "leak scan changed 0 hit", "pinning esclusa da commit",
            "commit solo conferma operator", "push separato conferma operator",
        ],
        "gate": "proposta soltanto; commit/push gate operator separati",
    }


def ab_offline(root: Path = ROOT) -> dict[str, Any]:
    """A/B offline deterministico: feedback ACI vs dump integrale.

    Misura caratteri restituiti view100/search50 su file reale del repo
    contro lettura integrale: proxy token, non outcome reale.
    """
    target = root / "src/fangbridge/lazy_integration.py"
    full_chars = len(target.read_text(encoding="utf-8")) \
        if target.exists() else 0
    view = view_file(target, 1, VIEW_MAX_LINES)
    view_chars = sum(len(line) for line in view.get("lines", []))
    found = search("def ", root / "src/fangbridge", SEARCH_MAX_HITS)
    search_chars = sum(len(h["text"]) for h in found["hits"])
    return {
        "schema": "fangbridge.aci-ab-offline/1", "synthetic": True,
        "full_file_chars": full_chars, "view100_chars": view_chars,
        "view_reduction_pct": round(
            100 * (1 - view_chars / full_chars), 1) if full_chars else None,
        "search50_hits": found["hit_count"],
        "search50_chars": search_chars,
        "note": "proxy offline; promozione solo outcome reali A/B "
                ">=25/variante, zero critici, gate operator",
    }
