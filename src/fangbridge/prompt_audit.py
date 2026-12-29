"""Fase256 — fang-prompt-audit: audit locale deterministico, read-only.

Pattern dal report 253 (metodo Anthropic prompt/harness audit +
AgentCompass), reimplementato zero-token: nessuna rete, nessun modello,
nessuna scrittura, nessun auto-apply (diff solo proposto nel report).
Inventaria istruzioni/skill/hook/schemi dichiarati, esclude per
costruzione segreti/sessioni/memoria personale/DB runtime, redige i
pattern segreto (solo conteggi + hash evidenza, mai l'estratto).
Finding = candidati deterministici con confidenza, non verita': la
cancellazione di istruzioni richiede A/B su outcome e gate operator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

SCHEMA = "fangbridge.prompt-audit/1"
MAX_FILE_BYTES = 512_000
MAX_FILES = 400

# Esclusioni obbligatorie (report 253): mai letti, solo conteggiati.
EXCLUDED_NAMES = {".env", "secrets.env", "credentials", "config.toml"}
EXCLUDED_SUFFIXES = (".db", ".sqlite", ".sqlite3", ".key", ".pem", ".p12")
EXCLUDED_PARTS = {"sessions", "memory", ".git", "__pycache__", "node_modules",
                  "backups", "logs", "crashes", "data"}
SECRET_NAME_RE = re.compile(
    r"(secret|credential|token|password|passwd|api[_-]?key|private[_-]?key)",
    re.IGNORECASE)

# Superfici di default relative alla root repo (se esistono).
DEFAULT_SURFACES = (
    "instructions.md", "AGENTS.md", "CLAUDE.md", "global_compact.md",
    "instructions", "hooks", "config/tool-catalog.json",
    "config/component-state.json", "skills",
)
TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".toml", ".yaml", ".yml"}

SECRET_VALUE_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|Bearer\s+[A-Za-z0-9._-]{16,}"
    r"|(?:api[_-]?key|password|passwd|secret|token)\s*[:=]\s*['\"][^'\"]{8,}['\"])",
    re.IGNORECASE)
# Keep-list: righe portanti (sicurezza/classe dati/segreti/gate/rollback/
# completamento) non sono flag booster/rituale: sono contesto, non vincolo
# obsoleto (lezione report 253, niente potatura percentuale).
KEEP_RE = re.compile(
    r"(SECRET|INTERNAL|classe dati|data class|segret|password|chiave|"
    r"gate operator|approvazione operator|rollback|completamento|fail-closed|"
    r"mai (?:inviare|push|spend)|never (?:send|push|spend))", re.IGNORECASE)

RULES: tuple[tuple[str, re.Pattern[str], str, str, int], ...] = (
    # id, pattern, confidenza, azione proposta, risparmio stimato token/riga
    ("booster-enfasi",
     re.compile(r"\b(ALWAYS|NEVER|MUST|CRITICAL|SEMPRE|MAI|OBBLIGATORIO|"
                r"CRITICO|IMPORTANTISSIMO)\b.*\b(ALWAYS|NEVER|MUST|CRITICAL|"
                r"SEMPRE|MAI|OBBLIGATORIO|CRITICO)\b"),
     "medium", "valutare se enfasi compensa un limite non piu presente", 4),
    ("rituale-riverifica",
     re.compile(r"(riverifica|re-?verif|double[- ]check|verifica di nuovo|"
                r"ricontrolla sempre|always re-?check)", re.IGNORECASE),
     "medium", "sostituire rituale con criterio di completamento mirato", 6),
    ("delega-review-obbligatoria",
     re.compile(r"(sempre (?:un )?subagente|always delegate|delega sempre|"
                r"reviewer su ogni|review (?:on )?every tool call|"
                r"revisione obbligatoria di ogni)", re.IGNORECASE),
     "high", "delega/review solo dove outcome A/B lo giustifica", 8),
    ("scratchpad-manuale",
     re.compile(r"(scratchpad|chain[- ]of[- ]thought|ragiona passo passo|"
                r"think step by step)", re.IGNORECASE),
     "low", "valutare structured output / reasoning nativo del modello", 5),
    ("segreto-nel-prompt",
     re.compile(r"(incolla|paste|metti|inserisci|scrivi).{0,40}"
                r"(api[_ -]?key|chiave|password|token|segreto).{0,30}"
                r"(prompt|chat|messaggio)", re.IGNORECASE),
     "high", "segreti solo processo da fonte 600, mai nel prompt", 0),
    ("egress-classe-dati",
     re.compile(r"(invia|upload|carica|send).{0,40}\b(INTERNAL|SECRET)\b",
                re.IGNORECASE),
     "high", "INTERNAL/SECRET mai verso rete/free/skill: verificare gate", 0),
    ("azione-senza-gate",
     re.compile(r"^\s*[-*]?\s*(push|deploy|spendi|registra|pubblica)\b"
                r"(?!.*(gate|operator|approv|conferma))", re.IGNORECASE),
     "low", "candidato: push/spesa/registrazione richiedono gate operator", 0),
)
REF_RE = re.compile(r"\b(scripts/fang-[A-Za-z0-9_-]+|docs/[A-Za-z0-9_.-]+\.md|"
                    r"src/fangbridge/[A-Za-z0-9_/.-]+\.py|"
                    r"config/[A-Za-z0-9_.-]+\.(?:json|toml))\b")


def _excluded(path: Path, root: Path) -> bool:
    rel = path.relative_to(root) if path.is_relative_to(root) else path
    if any(part in EXCLUDED_PARTS for part in rel.parts):
        return True
    if path.name in EXCLUDED_NAMES or path.name.startswith(".env"):
        return True
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    return bool(SECRET_NAME_RE.search(path.name))


def _collect(root: Path, surfaces: tuple[str, ...]
             ) -> tuple[list[Path], int, int]:
    files: list[Path] = []
    excluded = 0
    over_cap = 0
    for surface in surfaces:
        base = root / surface
        candidates: list[Path] = []
        if base.is_file():
            candidates = [base]
        elif base.is_dir():
            candidates = sorted(p for p in base.rglob("*") if p.is_file())
        for path in candidates:
            if path.is_symlink() or _excluded(path, root):
                excluded += 1
                continue
            if path.suffix.lower() not in TEXT_SUFFIXES:
                excluded += 1
                continue
            if len(files) >= MAX_FILES:
                over_cap += 1
                continue
            files.append(path)
    return files, excluded, over_cap


def _finding(rule: str, rel: str, line_no: int, line: str, confidence: str,
             action: str, saving: int, *, secret: bool = False) -> dict[str, Any]:
    return {
        "rule": rule, "file": rel, "line": line_no,
        "confidence": confidence,
        "evidence_hash": hashlib.sha256(line.encode()).hexdigest()[:12],
        # Estratto solo se non segreto; per i segreti solo hash+conteggio.
        "excerpt": None if secret else line.strip()[:160],
        "proposed_action": action,
        "est_token_saving": saving,
        "regression_risk": "unknown_until_ab",
        "auto_apply": False,
    }


def _scan_line(root: Path, rel: str, line_no: int, line: str,
               seen_lines: dict[str, list[tuple[str, int]]]
               ) -> list[dict[str, Any]]:
    if SECRET_VALUE_RE.search(line):
        return [_finding(
            "pattern-segreto-redatto", rel, line_no, line, "high",
            "rimuovere valore, ruotare se reale, fonte segreti 600",
            0, secret=True)]
    normalized = re.sub(r"\s+", " ", line.strip().lower())
    if len(normalized) >= 40 and rel.rsplit(".", 1)[-1] in ("md", "txt"):
        seen_lines[normalized].append((rel, line_no))
    keep = bool(KEEP_RE.search(line))
    found = [_finding(rule, rel, line_no, line, confidence, action, saving)
             for rule, pattern, confidence, action, saving in RULES
             if pattern.search(line)
             and not (keep and rule in ("booster-enfasi",
                                        "rituale-riverifica"))]
    stale_conf = "low" if rel.startswith("skills/") else "high"
    found += [_finding("riferimento-stale", rel, line_no, line, stale_conf,
                       f"riferimento inesistente: {ref}", 2)
              for ref in REF_RE.findall(line) if not (root / ref).exists()]
    return found


def audit(root: Path, surfaces: tuple[str, ...] = DEFAULT_SURFACES) -> dict[str, Any]:
    """Audit read-only: legge solo le superfici dichiarate, non scrive."""
    root = root.resolve()
    files, excluded, over_cap = _collect(root, surfaces)
    findings: list[dict[str, Any]] = []
    inventory: list[dict[str, Any]] = []
    seen_lines: dict[str, list[tuple[str, int]]] = defaultdict(list)
    total_bytes = 0
    for path in files:
        raw = path.read_bytes()[:MAX_FILE_BYTES]
        total_bytes += len(raw)
        rel = str(path.relative_to(root))
        inventory.append({
            "file": rel, "bytes": len(raw),
            "est_tokens": len(raw) // 4,
            "sha256": hashlib.sha256(raw).hexdigest(),
        })
        text = raw.decode("utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), 1):
            findings += _scan_line(root, rel, line_no, line, seen_lines)
    secret_hits = sum(1 for f in findings
                      if f["rule"] == "pattern-segreto-redatto")
    for normalized, places in sorted(seen_lines.items()):
        distinct = sorted(set(places))
        if len(distinct) > 1:
            rel, line_no = distinct[1]
            findings.append(_finding(
                "duplicazione-esatta", rel, line_no, normalized, "high",
                f"riga duplicata in {len(distinct)} posti: tenere una fonte",
                len(normalized) // 4))
    findings.sort(key=lambda f: (f["file"], f["line"], f["rule"]))
    by_rule: dict[str, int] = defaultdict(int)
    for f in findings:
        by_rule[f["rule"]] += 1
    return {
        "schema": SCHEMA, "state": "shadow", "read_only": True,
        "zero_token": True, "network": False, "auto_apply": False,
        "exclusions": [".env/secrets/credenziali", "sessioni",
                       "memoria personale", "DB runtime", "file SECRET",
                       "symlink"],
        "counts": {
            "files_scanned": len(files), "files_excluded": excluded,
            "files_over_cap": over_cap,
            "bytes": total_bytes, "est_tokens": total_bytes // 4,
            "findings": len(findings), "secret_pattern_hits": secret_hits,
            "by_rule": dict(sorted(by_rule.items())),
            "est_token_saving_total": sum(
                f["est_token_saving"] for f in findings),
        },
        "inventory": inventory,
        "findings": findings,
        "gate": ("nessuna cancellazione senza A/B outcome (>=10% beneficio, "
                 "zero critici) e gate operator"),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fang-prompt-audit")
    parser.add_argument("--root", default=".")
    parser.add_argument("--surface", action="append", default=[],
                        help="superficie relativa extra (ripetibile)")
    parser.add_argument("--apply", action="store_true",
                        help="rifiutato: audit read-only, diff solo proposto")
    parser.add_argument("--out", default=None,
                        help="rifiutato: nessuna scrittura, solo stdout")
    args = parser.parse_args(argv)
    if args.apply or args.out:
        print(json.dumps({"ok": False, "error": "auto_apply_refused",
                          "detail": "fang-prompt-audit e read-only: "
                                    "nessuna scrittura, nessun auto-apply"}))
        return 2
    surfaces = DEFAULT_SURFACES + tuple(args.surface)
    print(json.dumps(audit(Path(args.root), surfaces),
                     ensure_ascii=False, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
