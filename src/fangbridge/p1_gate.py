"""Fase73/78/79/80/81/95 — Gate registry P1: audit offline, non installa.

Fase78: semgrep/safedep-vet opt_in (doc103). Fase79: dbhub opt_in
snapshot, diffci blocked (doc104). Fase80: playwright opt_in
public isolato, serena blocked gate RAM (doc105); gli altri
candidati restano not_installed/not_registered.
Fase81: arxiv subset interno + exa/firecrawl hosted keyless
public opt_in (doc106, nessuna registrazione/chiave).
Fase95: jscpd e markitdown sono CLI opt-in isolate con versioni/hash
registrati e harness sintetici; kokoro resta blocked finche' i gate
runtime/voce non sono soddisfatti. FreeLM resta blocked in attesa del
confronto pubblico.

Verifica coerenza registry/config esempi/harness: verdetti ammessi,
gate+kill per candidato, task harness esistenti, pattern pericolosi
assenti dalle config esempi, nessun segreto, controlli positivi.
Nessuna registrazione, chiave, spesa o esecuzione di candidati.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

VERDICTS = {
    "prova_cli_shadow", "osserva_shadow_condizionato",
    "prova_profilo_separato_on_demand", "osserva_poi_shadow_su_copia",
    "prova_cli", "prova_cli_query_public", "shadow_keyless_public",
    "osserva", "prova_subset_potata", "osserva_on_demand_offline",
    "blocked_pending_public_evidence", "opt_in_occasionale",
}
FORBIDDEN = [
    (r"@latest\b", "pin @latest vietato"),
    (r"--extension\b", "Playwright extension vietata"),
    (r"--storage-state\b", "storage-state vietato"),
    (r"--config[= ]auto\b", "Semgrep --config auto vietato"),
    (r"vet cloud quickstart", "SafeDep cloud/chiave vietati"),
    (r"diffci init", "DiffCI init vietato in prova 1"),
    (r"dbhub.*--transport http", "DBHub HTTP vietato, solo stdio"),
]
NEGATION = re.compile(r"vietat|mai |niente|non |ASSENTE|DISABLED|esempio NON",
                      re.I)
SECRET_LIKE = re.compile(
    r"(api[_-]?key|token|password|secret)\s*[:=]\s*[\"']?[A-Za-z0-9_\-]{16,}",
    re.I)
OPT_IN_ALLOWED = {"semgrep", "safedep-vet", "dbhub", "diffci",
                  "playwright", "serena", "arxiv", "exa",
                  "firecrawl"}  # diffci/serena blocked
FASE95_OPT_IN_ALLOWED = {"jscpd", "markitdown"}
# FreeLM remains blocked until its public comparison evidence is available.
BLOCKED_ONLY = {"freelm", "kokoro"}
# Hosted/internal Fase81: nessun artefatto locale da hashare,
# pin = endpoint+allowlist+versione osservata (p1-pins/doc106).
HOSTED_INTERNAL = {"arxiv", "exa", "firecrawl"}
POSITIVE_CHECKS = {
    "config/p1-examples/diffci.env.example": "DO_NOT_TRACK=1",
    "config/p1-examples/serena-project.yml.example": "read_only: true",
    "config/p1-examples/dbhub.toml.example": "readonly = true",
    "config/p1-examples/diffci.env.example": "DIFFCI_NO_SEND=1",
    "config/semgrep-rules.yml": "fangbridge-shell-true",
    "config/p1-examples/arxiv-subset.json.example": "min_interval_seconds",
    "config/p1-examples/exa-firecrawl-mcp.json.example":
        "firecrawl_scrape",
    "config/p1-examples/playwright-mcp.json.example": "--isolated",
    "config/p1-examples/kokoro.env.example": "DA_REGISTRARE_AL_PIN",
}


def load_registry(root: Path) -> dict[str, Any]:
    return json.loads((root / "config/p1-gate-registry.json")
                      .read_text(encoding="utf-8"))


def audit(root: Path) -> list[str]:
    findings: list[str] = []
    if not (root / "docs/98-fase73-p1-gate-registry.md").exists():
        findings.append("manca docs/98-fase73-p1-gate-registry.md")
    try:
        registry = load_registry(root)
    except (OSError, ValueError) as exc:
        return findings + [f"registry illeggibile: {type(exc).__name__}"]
    candidates = registry.get("candidates", [])
    ids = [c.get("id") for c in candidates]
    if len(ids) != len(set(ids)):
        findings.append("id candidati duplicati")
    tasks: dict[str, Any] = {}
    tasks_path = root / "evals/p1-tasks.jsonl"
    if not tasks_path.exists():
        findings.append("manca evals/p1-tasks.jsonl")
    else:
        for i, line in enumerate(
                tasks_path.read_text(encoding="utf-8").splitlines(), 1):
            if line.strip():
                try:
                    obj = json.loads(line)
                    tasks[obj["id"]] = obj
                    if not obj.get("gate"):
                        findings.append(f"p1-tasks.jsonl:{i} gate mancante")
                except (ValueError, KeyError):
                    findings.append(f"p1-tasks.jsonl:{i} riga non valida")
    try:
        pins = json.loads((root / "config/p1-pins.json").read_text(
            encoding="utf-8"))
    except (OSError, ValueError):
        pins = {}
        findings.append("p1-pins.json illeggibile")
    for cand in candidates:
        cid = cand.get("id", "?")
        if cand.get("verdict") not in VERDICTS:
            findings.append(f"{cid}: verdetto non ammesso {cand.get('verdict')}")
        if cid in BLOCKED_ONLY:
            if cand.get("status") != "blocked":
                if cid == "freelm":
                    findings.append("freelm: deve restare blocked finche' "
                                    "il gate pubblico non passa")
                else:
                    findings.append(f"{cid}: deve restare blocked finche' "
                                    "il gate runtime/voce non passa")
        elif cid in FASE95_OPT_IN_ALLOWED:
            if cand.get("status") not in ("opt_in", "blocked"):
                findings.append(f"{cid}: status Fase95 deve essere "
                                f"opt_in/blocked, trovato {cand.get('status')}")
            if cand.get("status") == "opt_in":
                pin = pins.get(cid, {})
                digest_field = ("integrity_sha512" if cid == "jscpd"
                                else "sha256")
                digest = str(pin.get(digest_field, ""))
                if cid == "jscpd":
                    digest_ok = bool(re.fullmatch(
                        r"sha512-[A-Za-z0-9+/]{86}={0,2}", digest))
                else:
                    digest_ok = bool(re.fullmatch(r"[0-9a-f]{64}", digest))
                if (pin.get("status") != "opt_in"
                        or pin.get("version") != cand.get("pin_version")
                        or pin.get("license") != cand.get("license")
                        or not digest_ok):
                    findings.append(f"{cid}: pin opt_in non coerente "
                                    "(versione/licenza/hash)")
        elif cid in OPT_IN_ALLOWED:
            if cand.get("status") not in ("opt_in", "blocked"):
                findings.append(f"{cid}: status Fase78-80 deve essere "
                                f"opt_in/blocked, trovato "
                                f"{cand.get('status')}")
            if cand.get("status") == "opt_in" and not (
                    cand.get("pin_version") and cand.get("license")
                    and (cid in HOSTED_INTERNAL
                         or len(str(cand.get("pin_sha256", "")))
                         in (64, 88))):
                findings.append(f"{cid}: opt_in senza pin "
                                "versione+sha256+licenza")
        elif cand.get("status") not in ("not_installed",
                                        "not_registered"):
            findings.append(f"{cid}: status deve restare non installato/"
                            f"registrato, trovato {cand.get('status')}")
        if cid == "diffci" and cand.get("status") != "blocked":
            findings.append("diffci: deve restare blocked finche' "
                            "backtest gate non passa (doc104)")
        if cid == "serena" and cand.get("status") != "blocked":
            findings.append("serena: deve restare blocked finche' "
                            "gate RAM non passa (doc105)")
        if cid == "playwright" and cand.get("status") != "opt_in":
            findings.append("playwright: status Fase80 opt_in "
                            "(doc105)")
        for field in ("form", "data_class", "gate", "kill", "example"):
            if not cand.get(field):
                findings.append(f"{cid}: campo {field} mancante")
        if cand.get("task") not in tasks:
            findings.append(f"{cid}: task harness {cand.get('task')} assente")
        example = root / str(cand.get("example", ""))
        if not example.exists():
            findings.append(f"{cid}: esempio {cand.get('example')} assente")
    examples_dir = root / "config/p1-examples"
    for path in sorted(examples_dir.glob("*")) if examples_dir.is_dir() else []:
        for i, line in enumerate(
                path.read_text(encoding="utf-8", errors="replace")
                .splitlines(), 1):
            if SECRET_LIKE.search(line) and "DA_REGISTRARE" not in line:
                findings.append(f"{path.name}:{i} possibile segreto")
            for pattern, msg in FORBIDDEN:
                if re.search(pattern, line, re.I) and not NEGATION.search(line):
                    findings.append(f"{path.name}:{i} {msg}")
    for rel, needle in POSITIVE_CHECKS.items():
        path = root / rel
        if not path.exists() or needle not in path.read_text(
                encoding="utf-8", errors="replace"):
            findings.append(f"{rel}: manca controllo positivo '{needle}'")
    return findings


def hashes(root: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    for rel in ("config/p1-gate-registry.json", "config/p1-pins.json",
                "config/semgrep-rules.yml", "evals/p1-tasks.jsonl",
                "evals/p1-gate-comuni.md"):
        path = root / rel
        if path.exists():
            out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    examples = root / "config/p1-examples"
    if examples.is_dir():
        for path in sorted(examples.glob("*")):
            out[str(path.relative_to(root))] = hashlib.sha256(
                path.read_bytes()).hexdigest()
    return out
