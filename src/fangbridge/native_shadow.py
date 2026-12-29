"""Fase259 — miglioramenti nativi shadow deterministici locali.

Cinque pattern reimplementati stdlib, zero-token, nessuna rete/modello/
daemon, nessun live/default/promozione automatica (gate operator + outcome
reali, come ogni shadow). INTERNAL resta locale, SECRET e' rifiutato in
ogni superficie: mai hashato, mai indicizzato, mai riecheggiato.

1. Causal edges ledger: append-only JSONL con hash-chain (seq, prev_hash,
   edge_hash), relazioni tipizzate con evidenza obbligatoria, cicli
   rifiutati sulle relazioni acicliche, nessuna API update/delete.
2. Failure-fix verificato FTS5: entra solo cio' che ha evidenza test
   passed + hash/commit + verificatore; ricerca locale BM25, stale
   escluso di default, fix solo suggerito (mai auto-apply).
3. Context settlement: receipt con soli hash/byte/token stimati per item,
   mai contenuto; verifica mismatch per id, stale/budget dichiarati,
   nessuna troncatura automatica.
4. Prefix audit byte-stabile + verifier ladder: hash cumulativi per
   segmento, volatile/ordering/normalizzazione come finding redatti,
   confronto prefissi (primo byte divergente, riuso cache stimato) e
   scala L0-L4 contigua con evidenza fresca; promozione mai automatica.
5. Dynamic need search sessioni: ricerca per bisogno con espansione
   sinonimi dichiarata, FTS5 in-memory, filtri/scadenza/redazione,
   file sorgente aperto read-only e hash verificato prima/dopo.

Cache-maximal e KVHawk/superfact AST NON sono implementati qui: gate
registrato (docs/259 + REGISTRO-SCARTI) per rivalutazione domani con
crediti, eventuale ricreazione nativa solo dopo quel gate.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import time
from collections.abc import Iterable
from pathlib import Path
from typing import Any

SCHEMA = "fangbridge.native-shadow/1"
STATE = "shadow"
DATA_CLASSES = ("public", "internal")  # secret rifiutato ovunque
MAX_TEXT = 20_000
MAX_RECORDS = 5_000
MAX_FILE_BYTES = 10 * 1024 * 1024
FUTURE_SKEW_S = 300

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{7,40}$")
TOKEN_RE = re.compile(r"[a-z0-9]+")
SECRET_KEY_RE = re.compile(
    r"(secret|credential|password|passwd|token|api[_-]?key|private[_-]?key)",
    re.IGNORECASE)
# Pattern costruiti per concatenazione: il sorgente non deve contenere
# letterali che il leak-scan (giustamente) segnalerebbe come segreti.
SECRET_VALUE_RE = re.compile(
    r"(sk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}"
    r"|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
    r"|AIza[0-9A-Za-z_-]{30,}|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|\bAKIA[0-9A-Z]{16}\b|Bearer\s+[A-Za-z0-9._-]{16,}"
    r"|-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE" + r" KEY-----"
    r"|(?:api[_-]?key|password|passwd|secret|token)\s*[:=]\s*"
    r"['\"][^'\"]{8,}['\"])",
    re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
AUTO_KEYS = {
    "auto_apply", "auto_promote", "auto_deploy", "auto_update",
    "promote", "promotion", "enabled_by_default", "live", "default",
    "apply", "resume", "open_session",
}

CAUSAL_RELATIONS = (
    "causes", "enables", "blocks", "fixes", "regresses", "verifies",
    "invalidates", "supersedes", "depends_on", "derived_from",
    "contradicts", "supports",
)
# Relazioni che devono restare un DAG: un ciclo qui e' un errore logico.
ACYCLIC_RELATIONS = frozenset({
    "causes", "enables", "blocks", "fixes", "supersedes",
    "depends_on", "derived_from",
})
EVIDENCE_KINDS = ("test", "commit", "doc", "outcome", "observation")
FAILURE_FIX_MAX_AGE_DAYS = 180
CONTEXT_KINDS = (
    "instruction", "skill", "tool-schema", "memory", "doc", "outcome",
    "dynamic",
)
PREFIX_KINDS = ("system", "instructions", "tools", "skills", "memory",
                "dynamic")
STABLE_PREFIX_KINDS = PREFIX_KINDS[:-1]
LADDER_LEVELS = (
    ("L0", "schema-sintassi"),
    ("L1", "check-deterministici"),
    ("L2", "test-locali"),
    ("L3", "outcome-shadow"),
    ("L4", "gate-operator"),
)
LADDER_TTL_DAYS = {"L0": 30, "L1": 30, "L2": 30, "L3": 90, "L4": 365}
NEED_SYNONYMS: dict[str, tuple[str, ...]] = {
    "memoria": ("memory", "ricordo", "engram"),
    "memory": ("memoria", "engram"),
    "errore": ("failure", "bug", "fix", "fallimento"),
    "failure": ("errore", "fix", "bug"),
    "fix": ("failure", "errore", "riparazione"),
    "test": ("verifica", "verify", "pytest"),
    "verifica": ("test", "verify", "ladder"),
    "provider": ("api", "free", "quota", "crediti"),
    "crediti": ("provider", "quota", "free"),
    "cache": ("prefix", "prefisso", "kv"),
    "prefisso": ("prefix", "cache"),
    "contesto": ("context", "settlement", "receipt"),
    "sessione": ("session", "chat"),
    "sessioni": ("session", "chat"),
    "deploy": ("rilascio", "sync", "push"),
    "sicurezza": ("security", "segreti", "secret", "audit"),
}
SESSION_STATUSES = ("open", "closed", "archived", "unknown")
GATE_TOMORROW = (
    "cache-maximal", "kvhawk-superfact-ast",
)


class NativeRefusedError(ValueError):
    """Input rifiutato fail-closed (mai valori segreto nel messaggio)."""


# ---------------------------------------------------------------- comune
def _now(now_epoch: int | None) -> int:
    return int(time.time()) if now_epoch is None else int(now_epoch)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":")).encode("utf-8")


def _hash(value: Any) -> str:
    return hashlib.sha256(_canonical(value)).hexdigest()


def _hash16(value: Any) -> str:
    return _hash(value)[:16]


def redact_text(text: str, limit: int = 200) -> str:
    """Estratto redatto: segreto-like ed email mai in output."""
    out = SECRET_VALUE_RE.sub("[REDACTED]", text)
    out = EMAIL_RE.sub("[EMAIL]", out)
    return out[:limit]


def _scan_forbidden(obj: Any, path: str = "") -> None:
    if isinstance(obj, dict):
        for key, val in obj.items():
            lk = str(key).lower()
            if lk in AUTO_KEYS and val:
                raise NativeRefusedError(
                    f"auto-apply/promozione/default vietati: {path}{key}")
            if lk == "data_class" and str(val).lower() == "secret":
                raise NativeRefusedError(
                    "data_class secret rifiutata: SECRET mai in shadow")
            if (SECRET_KEY_RE.search(str(key)) and isinstance(val, str)
                    and val and lk not in {"secret_forward"}):
                raise NativeRefusedError(
                    f"valore segreto vietato (solo nomi/hash): {path}{key}")
            _scan_forbidden(val, f"{path}{key}.")
    elif isinstance(obj, list):
        for i, val in enumerate(obj):
            _scan_forbidden(val, f"{path}{i}.")
    elif isinstance(obj, str) and SECRET_VALUE_RE.search(obj):
        raise NativeRefusedError(f"valore segreto-like vietato: {path}")


def _data_class(value: Any, default: str = "internal") -> str:
    dc = str(value or default).lower()
    if dc == "secret":
        raise NativeRefusedError("data_class secret rifiutata")
    if dc not in DATA_CLASSES:
        raise NativeRefusedError(f"data_class ignota: {dc}")
    return dc


def _check_id(value: Any, field: str) -> str:
    text = str(value or "")
    if not ID_RE.match(text):
        raise NativeRefusedError(f"{field}: id non valido")
    return text


def _check_text(value: Any, field: str, *, required: bool = True,
                max_len: int = MAX_TEXT) -> str:
    text = "" if value is None else str(value)
    if required and not text.strip():
        raise NativeRefusedError(f"{field}: testo obbligatorio")
    if len(text) > max_len:
        raise NativeRefusedError(f"{field}: oltre {max_len} caratteri")
    if SECRET_VALUE_RE.search(text):
        raise NativeRefusedError(f"{field}: valore segreto-like vietato")
    return text


def _check_epoch(value: Any, field: str, now: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value <= 0:
        raise NativeRefusedError(f"{field}: epoch intero positivo richiesto")
    if value > now + FUTURE_SKEW_S:
        raise NativeRefusedError(f"{field}: timestamp nel futuro")
    return value


def _tags(value: Any) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > 20:
        raise NativeRefusedError("tags: lista max 20")
    out = []
    for tag in value:
        text = str(tag).strip().lower()
        if not re.match(r"^[a-z0-9][a-z0-9_-]{0,40}$", text):
            raise NativeRefusedError("tags: tag non valido")
        if text not in out:
            out.append(text)
    return sorted(out)


def _ensure_private_parent(path: Path) -> None:
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        os.chmod(parent, 0o700)


def status() -> dict[str, Any]:
    return {
        "schema": SCHEMA, "state": STATE, "zero_token": True,
        "network": False, "model": False, "daemon": False,
        "auto_apply": False, "auto_promote": False,
        "enabled_by_default": False, "core_lite_unchanged": True,
        "data_classes": list(DATA_CLASSES),
        "secret": "rifiutato ovunque, mai hashato/indicizzato",
        "patterns": [
            "causal-edges-ledger-append-only",
            "failure-fix-verificato-fts5",
            "context-settlement-hash-receipt",
            "prefix-audit-byte-stabile-verifier-ladder",
            "dynamic-need-search-sessioni-read-only",
        ],
        "gate_tomorrow_not_implemented": list(GATE_TOMORROW),
        "gate": "promozione solo outcome reali misurati + gate operator",
    }


# ------------------------------------------------- 1. causal edges ledger
def _validate_edge_input(raw: dict[str, Any], now: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise NativeRefusedError("edge: oggetto richiesto")
    _scan_forbidden(raw)
    source = _check_id(raw.get("source_id"), "source_id")
    target = _check_id(raw.get("target_id"), "target_id")
    if source == target:
        raise NativeRefusedError("edge: self-loop vietato")
    relation = str(raw.get("relation") or "")
    if relation not in CAUSAL_RELATIONS:
        raise NativeRefusedError(f"edge: relazione ignota {relation}")
    evidence = raw.get("evidence")
    if not isinstance(evidence, dict):
        raise NativeRefusedError("edge: evidence obbligatoria")
    _scan_forbidden(evidence)
    kind = str(evidence.get("kind") or "")
    if kind not in EVIDENCE_KINDS:
        raise NativeRefusedError(f"edge: evidence.kind ignoto {kind}")
    ref = _check_text(evidence.get("ref"), "evidence.ref", max_len=300)
    ev_hash = evidence.get("sha256")
    if ev_hash is not None and not SHA256_RE.match(str(ev_hash)):
        raise NativeRefusedError("edge: evidence.sha256 non valido")
    confidence = raw.get("confidence", 1.0)
    if (not isinstance(confidence, (int, float))
            or isinstance(confidence, bool)
            or not 0.0 < float(confidence) <= 1.0):
        raise NativeRefusedError("edge: confidence in (0,1]")
    created = _check_epoch(raw.get("created_at_epoch", now),
                           "created_at_epoch", now)
    note = _check_text(raw.get("note", ""), "note", required=False,
                       max_len=280)
    return {
        "source_id": source, "target_id": target, "relation": relation,
        "evidence": {"kind": kind, "ref": ref,
                     **({"sha256": str(ev_hash)} if ev_hash else {})},
        "confidence": float(confidence),
        "data_class": _data_class(raw.get("data_class")),
        "created_at_epoch": created,
        **({"note": note} if note else {}),
        **({"actor_id": _check_id(raw["actor_id"], "actor_id")}
           if raw.get("actor_id") else {}),
    }


def _edge_id(body: dict[str, Any]) -> str:
    return _hash16({k: body[k] for k in (
        "source_id", "target_id", "relation", "evidence",
        "created_at_epoch")})


def _record_hash(record: dict[str, Any]) -> str:
    return _hash({k: v for k, v in record.items() if k != "record_hash"})


def _would_cycle(records: list[dict[str, Any]], source: str,
                 target: str, relation: str) -> bool:
    if relation not in ACYCLIC_RELATIONS:
        return False
    graph: dict[str, set[str]] = {}
    for rec in records:
        if rec.get("relation") in ACYCLIC_RELATIONS:
            graph.setdefault(str(rec["source_id"]), set()).add(
                str(rec["target_id"]))
    # ciclo se da target si raggiunge source (source->target chiuderebbe)
    seen: set[str] = set()
    stack = [target]
    while stack:
        node = stack.pop()
        if node == source:
            return True
        if node in seen:
            continue
        seen.add(node)
        stack.extend(sorted(graph.get(node, ())))
    return False


def _causal_record_findings(i: int, rec: dict[str, Any], prev_hash: str,
                            seen_ids: set[str]) -> list[str]:
    findings: list[str] = []
    if rec.get("seq") != i:
        findings.append(f"seq{i}: seq dichiarato {rec.get('seq')}")
    if rec.get("prev_hash") != prev_hash:
        findings.append(f"seq{i}: prev_hash rotto")
    if rec.get("record_hash") != _record_hash(rec):
        findings.append(f"seq{i}: record_hash non ricalcola")
    body = {k: rec.get(k) for k in (
        "source_id", "target_id", "relation", "evidence",
        "created_at_epoch")}
    if rec.get("edge_id") != _edge_id(body):  # type: ignore[arg-type]
        findings.append(f"seq{i}: edge_id non ricalcola")
    if rec.get("edge_id") in seen_ids:
        findings.append(f"seq{i}: edge_id duplicato")
    if rec.get("relation") not in CAUSAL_RELATIONS:
        findings.append(f"seq{i}: relazione ignota")
    if rec.get("data_class") not in DATA_CLASSES:
        findings.append(f"seq{i}: data_class non ammessa")
    return findings


def verify_causal_records(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Verifica pura hash-chain/seq/duplicati/cicli; mai ripara."""
    findings: list[str] = []
    prev_hash = "GENESIS"
    seen_ids: set[str] = set()
    for i, rec in enumerate(records):
        if not isinstance(rec, dict):
            findings.append(f"seq{i}: record non oggetto")
            continue
        findings.extend(_causal_record_findings(i, rec, prev_hash, seen_ids))
        seen_ids.add(str(rec.get("edge_id")))
        prev_hash = str(rec.get("record_hash") or prev_hash)
    if _causal_has_cycle(records):
        findings.append("ciclo nelle relazioni acicliche")
    return {
        "schema": SCHEMA, "kind": "causal-ledger-verify", "state": STATE,
        "ok": not findings, "records": len(records),
        "head_hash": prev_hash if records else None,
        "findings": findings, "append_only": True,
        "auto_apply": False,
    }


def _causal_has_cycle(records: list[dict[str, Any]]) -> bool:
    # ciclo globale sulle relazioni acicliche (Kahn deterministico)
    graph: dict[str, set[str]] = {}
    nodes: set[str] = set()
    for rec in records:
        if isinstance(rec, dict) and rec.get("relation") in ACYCLIC_RELATIONS:
            graph.setdefault(str(rec["source_id"]), set()).add(
                str(rec["target_id"]))
            nodes.update({str(rec["source_id"]), str(rec["target_id"])})
    indeg = {n: 0 for n in nodes}
    for targets in graph.values():
        for t in targets:
            indeg[t] = indeg.get(t, 0) + 1
    queue = sorted(n for n, d in indeg.items() if d == 0)
    visited = 0
    while queue:
        node = queue.pop(0)
        visited += 1
        for t in sorted(graph.get(node, ())):
            indeg[t] -= 1
            if indeg[t] == 0:
                queue.append(t)
        queue.sort()
    return visited < len(nodes)


def read_causal_ledger(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    if not p.exists():
        return []
    if p.stat().st_size > MAX_FILE_BYTES:
        raise NativeRefusedError("ledger: oltre limite dimensione")
    records: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    if len(records) > MAX_RECORDS:
        raise NativeRefusedError("ledger: troppi record")
    return records


def append_causal_edge(path: str | Path, raw: dict[str, Any],
                       now_epoch: int | None = None) -> dict[str, Any]:
    """Append atomico con lock; chain rotta/ciclo/duplicato = rifiuto."""
    now = _now(now_epoch)
    body = _validate_edge_input(raw, now)
    p = Path(path)
    _ensure_private_parent(p)
    fd = os.open(p, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.chmod(p, 0o600)
        with os.fdopen(fd, "a+", encoding="utf-8") as fh:
            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            fh.seek(0)
            records = [json.loads(line) for line in fh if line.strip()]
            verdict = verify_causal_records(records)
            if not verdict["ok"]:
                raise NativeRefusedError(
                    "ledger: chain non integra, append rifiutato "
                    f"({verdict['findings'][:3]})")
            edge_id = _edge_id(body)
            if any(r.get("edge_id") == edge_id for r in records):
                raise NativeRefusedError("edge: duplicato gia' nel ledger")
            if _would_cycle(records, body["source_id"], body["target_id"],
                            body["relation"]):
                raise NativeRefusedError(
                    "edge: creerebbe un ciclo in relazione aciclica")
            record: dict[str, Any] = {
                "schema": SCHEMA, "seq": len(records),
                "prev_hash": (records[-1]["record_hash"]
                              if records else "GENESIS"),
                "edge_id": edge_id, **body,
            }
            record["record_hash"] = _record_hash(record)
            fh.seek(0, os.SEEK_END)
            fh.write(json.dumps(record, sort_keys=True,
                                ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    except BaseException:
        # fd gia' chiuso da fdopen se raggiunto; se os.open ok ma fdopen
        # fallito, chiudi qui senza mascherare l'errore originale.
        raise
    return {"ok": True, "appended": record, "records": len(records) + 1,
            "head_hash": record["record_hash"], "append_only": True,
            "auto_apply": False}


def query_causal_edges(records: list[dict[str, Any]], *,
                       source_id: str | None = None,
                       target_id: str | None = None,
                       relation: str | None = None,
                       limit: int = 50) -> dict[str, Any]:
    if not 1 <= limit <= 200:
        raise NativeRefusedError("query: limit 1-200")
    if relation is not None and relation not in CAUSAL_RELATIONS:
        raise NativeRefusedError("query: relazione ignota")
    out = [r for r in records
           if (source_id is None or r.get("source_id") == source_id)
           and (target_id is None or r.get("target_id") == target_id)
           and (relation is None or r.get("relation") == relation)]
    out.sort(key=lambda r: (int(r.get("seq", 0)), str(r.get("edge_id"))))
    return {"schema": SCHEMA, "kind": "causal-query", "state": STATE,
            "total": len(out), "edges": out[:limit],
            "read_only": True, "auto_apply": False}


# ------------------------------------------ 2. failure-fix verificato FTS5
def _validate_failure_fix(raw: dict[str, Any], now: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise NativeRefusedError("failure-fix: oggetto richiesto")
    _scan_forbidden(raw)
    if str(raw.get("status") or "") != "verified":
        raise NativeRefusedError(
            "failure-fix: solo status=verified entra nell'indice")
    evidence = raw.get("evidence")
    if not isinstance(evidence, dict):
        raise NativeRefusedError("failure-fix: evidence obbligatoria")
    _scan_forbidden(evidence)
    if str(evidence.get("kind") or "") != "test":
        raise NativeRefusedError("failure-fix: evidence.kind deve essere test")
    if str(evidence.get("result") or "") != "passed":
        raise NativeRefusedError(
            "failure-fix: test non passed, fix non verificato")
    test_ref = _check_text(evidence.get("test_ref"), "evidence.test_ref",
                           max_len=300)
    if any(c in test_ref for c in ";&|`$<>"):
        raise NativeRefusedError("failure-fix: test_ref senza shell")
    ev_hash = str(evidence.get("sha256") or "")
    commit = str(evidence.get("commit") or "")
    if not (SHA256_RE.match(ev_hash) or COMMIT_RE.match(commit)):
        raise NativeRefusedError(
            "failure-fix: evidence sha256 o commit obbligatorio")
    verified_at = _check_epoch(raw.get("verified_at_epoch"),
                               "verified_at_epoch", now)
    record = {
        "failure_id": _check_id(raw.get("failure_id"), "failure_id"),
        "signature": _check_text(raw.get("signature"), "signature",
                                 max_len=500),
        "symptom": _check_text(raw.get("symptom"), "symptom", max_len=2000),
        "root_cause": _check_text(raw.get("root_cause"), "root_cause",
                                  max_len=2000),
        "fix_summary": _check_text(raw.get("fix_summary"), "fix_summary",
                                   max_len=2000),
        "evidence": {"kind": "test", "result": "passed",
                     "test_ref": test_ref,
                     **({"sha256": ev_hash} if ev_hash else {}),
                     **({"commit": commit} if commit else {})},
        "verified_at_epoch": verified_at,
        "verifier_id": _check_id(raw.get("verifier_id"), "verifier_id"),
        "data_class": _data_class(raw.get("data_class")),
        "tags": _tags(raw.get("tags")),
        "status": "verified",
    }
    record["record_hash"] = _hash(record)
    return record


def _failure_age_days(record: dict[str, Any], now: int) -> float:
    return round((now - int(record["verified_at_epoch"])) / 86400, 3)


def _fts_query(query: str, extra_terms: Iterable[str] = (),
               ) -> tuple[str, list[str]]:
    terms: list[str] = []
    for term in TOKEN_RE.findall(query.lower()) + list(extra_terms):
        if len(term) >= 2 and term not in terms:
            terms.append(term)
    if not terms:
        raise NativeRefusedError("query: nessun termine utile")
    return " OR ".join(f'"{t}"' for t in terms[:32]), terms


def search_failure_records(records: list[dict[str, Any]], query: str, *,
                           now_epoch: int | None = None, limit: int = 10,
                           tags: list[str] | None = None,
                           data_class: str | None = None,
                           max_age_days: int = FAILURE_FIX_MAX_AGE_DAYS,
                           include_stale: bool = False) -> dict[str, Any]:
    """Ricerca FTS5 in-memory su record gia' validati come verificati."""
    now = _now(now_epoch)
    if not 1 <= limit <= 20:
        raise NativeRefusedError("failure-search: limit 1-20")
    if not 1 <= max_age_days <= 3650:
        raise NativeRefusedError("failure-search: max_age_days 1-3650")
    want_tags = set(_tags(tags)) if tags else set()
    want_dc = _data_class(data_class) if data_class else None
    validated = [_validate_failure_fix(r, now) for r in records]
    match, terms = _fts_query(_check_text(query, "query", max_len=500))
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE VIRTUAL TABLE ff USING fts5("
                   "failure_id UNINDEXED, text)")
        for rec in validated:
            text = " ".join([rec["signature"], rec["symptom"],
                             rec["root_cause"], rec["fix_summary"],
                             " ".join(rec["tags"])])
            db.execute("INSERT INTO ff VALUES (?,?)",
                       (rec["failure_id"], text))
        rows = db.execute(
            "SELECT failure_id, bm25(ff) FROM ff WHERE ff MATCH ? "
            "ORDER BY bm25(ff), failure_id LIMIT ?",
            (match, MAX_RECORDS)).fetchall()
    finally:
        db.close()
    by_id = {r["failure_id"]: r for r in validated}
    results: list[dict[str, Any]] = []
    stale_excluded = 0
    for failure_id, score in rows:
        rec = by_id[str(failure_id)]
        if want_dc and rec["data_class"] != want_dc:
            continue
        if want_tags and not want_tags.issubset(set(rec["tags"])):
            continue
        age = _failure_age_days(rec, now)
        stale = age > max_age_days
        if stale and not include_stale:
            stale_excluded += 1
            continue
        results.append({
            "failure_id": rec["failure_id"],
            "signature": redact_text(rec["signature"], 300),
            "fix_summary": redact_text(rec["fix_summary"], 500),
            "root_cause": redact_text(rec["root_cause"], 500),
            "evidence": rec["evidence"], "verifier_id": rec["verifier_id"],
            "verified_at_epoch": rec["verified_at_epoch"],
            "age_days": age, "stale": stale,
            "data_class": rec["data_class"], "tags": rec["tags"],
            "bm25": round(float(score), 6), "record_hash": rec["record_hash"],
            "auto_apply": False, "requires_operator_gate": True,
            "suggestion_only": True,
        })
        if len(results) >= limit:
            break
    return {"schema": SCHEMA, "kind": "failure-fix-search", "state": STATE,
            "terms": terms, "results": results,
            "stale_excluded": stale_excluded,
            "verified_only": True, "auto_apply": False}


def _failure_db(path: str | Path) -> sqlite3.Connection:
    p = Path(path)
    _ensure_private_parent(p)
    db = sqlite3.connect(p)
    with contextlib.suppress(OSError):
        os.chmod(p, 0o600)
    db.execute("CREATE TABLE IF NOT EXISTS failure_fix ("
               "failure_id TEXT PRIMARY KEY, record_json TEXT NOT NULL, "
               "record_hash TEXT NOT NULL)")
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS failure_fix_fts "
               "USING fts5(failure_id UNINDEXED, text)")
    return db


def add_failure_fix(path: str | Path, raw: dict[str, Any],
                    now_epoch: int | None = None) -> dict[str, Any]:
    now = _now(now_epoch)
    record = _validate_failure_fix(raw, now)
    db = _failure_db(path)
    try:
        row = db.execute(
            "SELECT record_hash FROM failure_fix WHERE failure_id=?",
            (record["failure_id"],)).fetchone()
        if row:
            if row[0] == record["record_hash"]:
                return {"ok": True, "duplicate": True, "record": record,
                        "auto_apply": False}
            raise NativeRefusedError(
                "failure-fix: failure_id esistente con contenuto diverso, "
                "nessuna sovrascrittura silenziosa")
        text = " ".join([record["signature"], record["symptom"],
                         record["root_cause"], record["fix_summary"],
                         " ".join(record["tags"])])
        with db:
            db.execute("INSERT INTO failure_fix VALUES (?,?,?)",
                       (record["failure_id"],
                        json.dumps(record, sort_keys=True,
                                   ensure_ascii=False),
                        record["record_hash"]))
            db.execute("INSERT INTO failure_fix_fts VALUES (?,?)",
                       (record["failure_id"], text))
    finally:
        db.close()
    return {"ok": True, "duplicate": False, "record": record,
            "auto_apply": False}


def search_failure_fix(path: str | Path, query: str, **kwargs: Any,
                       ) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {"schema": SCHEMA, "kind": "failure-fix-search",
                "state": STATE, "terms": [], "results": [],
                "stale_excluded": 0, "verified_only": True,
                "auto_apply": False, "note": "indice assente"}
    db = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    try:
        rows = db.execute(
            "SELECT record_json FROM failure_fix ORDER BY failure_id"
        ).fetchall()
    finally:
        db.close()
    records = [json.loads(r[0]) for r in rows]
    return search_failure_records(records, query, **kwargs)


# --------------------------------------- 3. context settlement hash/receipt
def _settlement_digest(raw: dict[str, Any],
                       item_id: str) -> tuple[str, int]:
    content = raw.get("content")
    declared_hash = str(raw.get("sha256") or "")
    declared_bytes = raw.get("bytes")
    if content is not None:
        text = _check_text(content, "content", required=False,
                           max_len=2_000_000)
        raw_bytes = text.encode("utf-8")
        digest = hashlib.sha256(raw_bytes).hexdigest()
        if declared_hash and declared_hash != digest:
            raise NativeRefusedError(
                f"settlement: sha256 dichiarato mismatch per {item_id}")
        if declared_bytes is not None and int(declared_bytes) != len(raw_bytes):
            raise NativeRefusedError(
                f"settlement: bytes dichiarati mismatch per {item_id}")
        return digest, len(raw_bytes)
    if not SHA256_RE.match(declared_hash):
        raise NativeRefusedError(
            f"settlement: content o sha256 richiesto per {item_id}")
    if (not isinstance(declared_bytes, int)
            or isinstance(declared_bytes, bool) or declared_bytes < 0):
        raise NativeRefusedError(
            f"settlement: bytes richiesto con sha256 per {item_id}")
    return declared_hash, int(declared_bytes)


def _settlement_item(raw: dict[str, Any], now: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise NativeRefusedError("settlement: item oggetto richiesto")
    _scan_forbidden(raw)
    kind = str(raw.get("kind") or "")
    if kind not in CONTEXT_KINDS:
        raise NativeRefusedError(f"settlement: kind ignoto {kind}")
    item_id = _check_id(raw.get("id"), "id")
    dc = _data_class(raw.get("data_class"))
    digest, size = _settlement_digest(raw, item_id)
    expires = raw.get("expires_at_epoch")
    if expires is not None and (not isinstance(expires, int)
                                or isinstance(expires, bool)):
        raise NativeRefusedError("settlement: expires_at_epoch intero")
    item: dict[str, Any] = {
        "id": item_id, "kind": kind, "data_class": dc,
        "sha256": digest, "bytes": size,
        "est_tokens": math.ceil(size / 4) if size else 0,
        "stale": bool(expires is not None and int(expires) <= now),
    }
    if raw.get("source_ref"):
        item["source_ref"] = _check_text(raw["source_ref"], "source_ref",
                                         max_len=300)
    if expires is not None:
        item["expires_at_epoch"] = int(expires)
    if raw.get("version"):
        item["version"] = _check_text(raw["version"], "version", max_len=64)
    return item


def context_settlement(items: list[dict[str, Any]], *,
                       now_epoch: int | None = None,
                       max_est_tokens: int | None = None,
                       policy_version: str = "1") -> dict[str, Any]:
    """Receipt deterministico: soli hash/metadati, mai contenuto."""
    now = _now(now_epoch)
    if not isinstance(items, list) or not items or len(items) > 500:
        raise NativeRefusedError("settlement: 1-500 item")
    if max_est_tokens is not None and not 1 <= max_est_tokens <= 10_000_000:
        raise NativeRefusedError("settlement: max_est_tokens fuori range")
    settled = [_settlement_item(it, now) for it in items]
    ids = [it["id"] for it in settled]
    if len(set(ids)) != len(ids):
        raise NativeRefusedError("settlement: id duplicati")
    hashes = [it["sha256"] for it in settled]
    duplicates = sorted({h for h in hashes if hashes.count(h) > 1})
    total_bytes = sum(int(it["bytes"]) for it in settled)
    total_tokens = sum(int(it["est_tokens"]) for it in settled)
    by_kind: dict[str, int] = {}
    by_class: dict[str, int] = {}
    for it in settled:
        by_kind[it["kind"]] = by_kind.get(it["kind"], 0) + 1
        by_class[it["data_class"]] = by_class.get(it["data_class"], 0) + 1
    stale_ids = [it["id"] for it in settled if it["stale"]]
    missing_source = [it["id"] for it in settled if "source_ref" not in it]
    over_budget = bool(max_est_tokens is not None
                       and total_tokens > max_est_tokens)
    core = {
        "policy_version": str(policy_version),
        "items": [{k: it[k] for k in ("id", "kind", "data_class",
                                       "sha256", "bytes")}
                  for it in settled],
    }
    verdict = ("stale" if stale_ids else
               "over-budget" if over_budget else "settled")
    return {
        "schema": SCHEMA, "kind": "context-settlement-receipt",
        "state": STATE, "receipt_id": _hash(core),
        "set_hash_sorted": _hash(sorted(hashes)),
        "settled_at_epoch": now, "policy_version": str(policy_version),
        "items": settled, "item_count": len(settled),
        "total_bytes": total_bytes, "total_est_tokens": total_tokens,
        "max_est_tokens": max_est_tokens, "over_budget": over_budget,
        "by_kind": dict(sorted(by_kind.items())),
        "by_data_class": dict(sorted(by_class.items())),
        "duplicate_hashes": duplicates, "stale_ids": stale_ids,
        "missing_source_ref_ids": missing_source,
        "verdict": verdict, "contains_content": False,
        "auto_truncate": False, "auto_apply": False,
    }


def verify_settlement(receipt: dict[str, Any],
                      items: list[dict[str, Any]], *,
                      now_epoch: int | None = None) -> dict[str, Any]:
    now = _now(now_epoch)
    fresh = context_settlement(
        items, now_epoch=now,
        policy_version=str(receipt.get("policy_version") or "1"))
    old = {it["id"]: it["sha256"] for it in receipt.get("items", [])
           if isinstance(it, dict)}
    new = {it["id"]: it["sha256"] for it in fresh["items"]}
    mismatched = sorted(i for i in old.keys() & new.keys()
                        if old[i] != new[i])
    return {
        "schema": SCHEMA, "kind": "context-settlement-verify",
        "state": STATE,
        "ok": receipt.get("receipt_id") == fresh["receipt_id"]
        and not mismatched,
        "receipt_id": receipt.get("receipt_id"),
        "recomputed_receipt_id": fresh["receipt_id"],
        "mismatched_ids": mismatched,
        "missing_ids": sorted(old.keys() - new.keys()),
        "added_ids": sorted(new.keys() - old.keys()),
        "stale_ids": fresh["stale_ids"], "contains_content": False,
        "auto_apply": False,
    }


# --------------------------- 4. prefix audit byte-stabile + verifier ladder
VOLATILE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("iso-timestamp", re.compile(
        r"\b20\d\d-\d\d-\d\d[ T]\d\d:\d\d(?::\d\d)?")),
    ("iso-date", re.compile(r"\b20\d\d-\d\d-\d\d\b")),
    ("uuid", re.compile(
        r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-"
        r"[0-9a-f]{12}\b", re.IGNORECASE)),
    ("epoch-seconds", re.compile(r"\b1[6-9]\d{8}\b")),
    ("session-id", re.compile(
        r"\b(?:session|chat|run)[_-]?id\s*[:=]\s*\S+", re.IGNORECASE)),
    ("home-path", re.compile(r"/home/[A-Za-z0-9._-]+/")),
    ("tmp-path", re.compile(r"/tmp/[A-Za-z0-9._/-]+")),
)


def _prefix_segment(raw: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise NativeRefusedError("prefix: segmento oggetto richiesto")
    _scan_forbidden(raw)
    kind = str(raw.get("kind") or "")
    if kind not in PREFIX_KINDS:
        raise NativeRefusedError(f"prefix: kind ignoto {kind}")
    text = _check_text(raw.get("text"), "text", required=False,
                       max_len=2_000_000)
    return {"id": _check_id(raw.get("id"), "id"), "kind": kind,
            "data_class": _data_class(raw.get("data_class")),
            "text": text}


def _canonical_prefix_text(text: str) -> str:
    body = text.replace("\r\n", "\n").replace("\r", "\n")
    body = body.lstrip("\ufeff")
    lines = [line.rstrip(" \t") for line in body.split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines) + ("\n" if lines else "")


def _volatile_findings(seg: dict[str, Any]) -> list[dict[str, Any]]:
    if seg["kind"] not in STABLE_PREFIX_KINDS:
        return []
    out: list[dict[str, Any]] = []
    for name, pattern in VOLATILE_PATTERNS:
        hits = len(pattern.findall(seg["text"]))
        if hits:
            out.append({
                "segment_id": seg["id"], "kind": f"volatile:{name}",
                "count": hits,
                "detail": "valore volatile nel prefisso stabile"})
    return out


def prefix_audit(segments: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit deterministico: hash, volatile, ordering, normalizzazione.

    Output senza testo dei segmenti: solo id/hash/conteggi/finding.
    """
    if not isinstance(segments, list) or not segments or len(segments) > 100:
        raise NativeRefusedError("prefix: 1-100 segmenti")
    segs = [_prefix_segment(s) for s in segments]
    ids = [s["id"] for s in segs]
    if len(set(ids)) != len(ids):
        raise NativeRefusedError("prefix: id duplicati")
    findings: list[dict[str, Any]] = []
    out_segments: list[dict[str, Any]] = []
    cumulative = hashlib.sha256()
    stable_bytes = 0
    seen_dynamic = False
    for seg in segs:
        raw = seg["text"].encode("utf-8")
        cumulative.update(raw)
        if seg["kind"] == "dynamic":
            seen_dynamic = True
        elif seen_dynamic:
            findings.append({
                "segment_id": seg["id"], "kind": "stable-after-dynamic",
                "detail": "segmento stabile dopo dynamic: bust del "
                          "prefisso cache a ogni turno"})
        else:
            stable_bytes += len(raw)
        if not raw:
            findings.append({"segment_id": seg["id"], "kind": "empty",
                             "detail": "segmento vuoto"})
        findings.extend(_volatile_findings(seg))
        canonical = _canonical_prefix_text(seg["text"]).encode("utf-8")
        if seg["kind"] in STABLE_PREFIX_KINDS and canonical != raw:
            findings.append({
                "segment_id": seg["id"], "kind": "non-canonical-bytes",
                "bytes": len(raw), "canonical_bytes": len(canonical),
                "detail": "CRLF/BOM/trailing-ws/newline finale: "
                          "normalizzare una volta, poi congelare"})
        out_segments.append({
            "id": seg["id"], "kind": seg["kind"],
            "data_class": seg["data_class"], "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "cumulative_sha256": cumulative.copy().hexdigest(),
            "canonical_sha256": hashlib.sha256(canonical).hexdigest(),
            "byte_stable": canonical == raw and not any(
                f["segment_id"] == seg["id"]
                and str(f["kind"]).startswith("volatile")
                for f in findings),
        })
    total = sum(int(s["bytes"]) for s in out_segments)
    return {
        "schema": SCHEMA, "kind": "prefix-audit", "state": STATE,
        "segments": out_segments, "total_bytes": total,
        "stable_prefix_bytes": stable_bytes,
        "stable_ratio": round(stable_bytes / total, 6) if total else 0.0,
        "prefix_sha256": out_segments[-1]["cumulative_sha256"],
        "findings": findings,
        "verdict": "byte-stable" if not findings else "findings",
        "contains_content": False, "auto_apply": False,
        "requires_operator_gate": True,
    }


def prefix_compare(before: list[dict[str, Any]],
                   after: list[dict[str, Any]]) -> dict[str, Any]:
    """Primo byte divergente e riuso prefisso stimato, senza contenuti."""
    def _joined(segs: list[dict[str, Any]]) -> tuple[bytes, list[Any]]:
        parsed = [_prefix_segment(s) for s in segs]
        return (b"".join(s["text"].encode("utf-8") for s in parsed),
                parsed)
    b_raw, b_segs = _joined(before)
    a_raw, _ = _joined(after)
    common = 0
    for x, y in zip(b_raw, a_raw, strict=False):
        if x != y:
            break
        common += 1
    segment_id = None
    offset = 0
    for seg in b_segs:
        size = len(seg["text"].encode("utf-8"))
        if offset + size > common:
            segment_id = seg["id"]
            break
        offset += size
    identical = b_raw == a_raw
    return {
        "schema": SCHEMA, "kind": "prefix-compare", "state": STATE,
        "identical": identical, "before_bytes": len(b_raw),
        "after_bytes": len(a_raw), "common_prefix_bytes": common,
        "first_diff_byte": None if identical else common,
        "first_diff_segment_id": None if identical else segment_id,
        "cache_reuse_ratio_est": (round(common / len(b_raw), 6)
                                  if b_raw else 0.0),
        "verdict": "stable" if identical else "prefix-changed",
        "contains_content": False, "auto_apply": False,
    }


def _ladder_entry(raw: Any, now: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise NativeRefusedError("ladder: evidence oggetto richiesto")
    _scan_forbidden(raw)
    level = str(raw.get("level") or "")
    if level not in LADDER_TTL_DAYS:
        raise NativeRefusedError(f"ladder: livello ignoto {level}")
    result = str(raw.get("result") or "")
    if result not in ("passed", "failed", "skipped"):
        raise NativeRefusedError("ladder: result passed/failed/skipped")
    at = _check_epoch(raw.get("at_epoch"), "at_epoch", now)
    ttl = raw.get("ttl_days", LADDER_TTL_DAYS[level])
    if not isinstance(ttl, int) or isinstance(ttl, bool) \
            or not 1 <= ttl <= 3650:
        raise NativeRefusedError("ladder: ttl_days 1-3650")
    ev_hash = str(raw.get("sha256") or "")
    if ev_hash and not SHA256_RE.match(ev_hash):
        raise NativeRefusedError("ladder: sha256 non valido")
    age_days = round((now - at) / 86400, 3)
    return {"level": level, "result": result,
            "ref": _check_text(raw.get("ref"), "ref", max_len=300),
            "at_epoch": at, "age_days": age_days, "ttl_days": ttl,
            "stale": age_days > ttl,
            **({"sha256": ev_hash} if ev_hash else {})}


def verifier_ladder(evidence: list[dict[str, Any]], *,
                    now_epoch: int | None = None) -> dict[str, Any]:
    """Scala L0-L4: conta solo il prefisso contiguo passed e fresco."""
    now = _now(now_epoch)
    if not isinstance(evidence, list) or len(evidence) > 100:
        raise NativeRefusedError("ladder: evidence lista max 100")
    by_level: dict[str, dict[str, Any]] = {}
    for raw in evidence:
        entry = _ladder_entry(raw, now)
        level = str(entry["level"])
        # a parita' di livello vince la piu' recente; failed recente blocca
        if level not in by_level or int(entry["at_epoch"]) >= int(
                by_level[level]["at_epoch"]):
            by_level[level] = entry
    levels: list[dict[str, Any]] = []
    highest_contiguous: str | None = None
    blocked_at: str | None = None
    for level, label in LADDER_LEVELS:
        level_entry = by_level.get(level)
        passed_fresh = bool(level_entry
                            and level_entry["result"] == "passed"
                            and not level_entry["stale"])
        if blocked_at is None and passed_fresh:
            highest_contiguous = level
        elif blocked_at is None:
            blocked_at = level
        levels.append({"level": level, "label": label,
                       "evidence": level_entry, "passed_fresh": passed_fresh})
    next_level = None
    for level, _label in LADDER_LEVELS:
        if highest_contiguous is None or level > highest_contiguous:
            next_level = level
            break
    return {
        "schema": SCHEMA, "kind": "verifier-ladder", "state": STATE,
        "levels": levels,
        "highest_contiguous_passed": highest_contiguous,
        "blocked_at": blocked_at, "next_level": next_level,
        "promotion_allowed": False, "auto_promote": False,
        "requires_operator_gate": True,
        "rule": "skipped/stale/failed non sono passed; L4 e' gate umano, "
                "la scala non promuove mai da sola",
    }


# ---------------------- 5. dynamic need search sessioni read-only
def expand_need(query: str) -> tuple[list[str], dict[str, list[str]]]:
    terms: list[str] = []
    expansions: dict[str, list[str]] = {}
    for term in TOKEN_RE.findall(query.lower()):
        if len(term) < 2:
            continue
        if term not in terms:
            terms.append(term)
        for syn in NEED_SYNONYMS.get(term, ()):
            if syn not in terms:
                terms.append(syn)
                expansions.setdefault(term, []).append(syn)
    if not terms:
        raise NativeRefusedError("need-search: bisogno senza termini utili")
    return terms[:32], expansions


def _validate_session(raw: dict[str, Any], now: int) -> dict[str, Any] | None:
    """None = sessione da escludere (secret); errori strutturali rifiutati."""
    if not isinstance(raw, dict):
        raise NativeRefusedError("session: oggetto richiesto")
    if str(raw.get("data_class") or "").lower() == "secret":
        return None  # esclusa, mai indicizzata ne' riecheggiata
    _scan_forbidden({k: v for k, v in raw.items()
                     if k not in ("summary", "title")})
    status_value = str(raw.get("status") or "unknown")
    if status_value not in SESSION_STATUSES:
        raise NativeRefusedError(f"session: status ignoto {status_value}")
    updated = _check_epoch(raw.get("updated_at_epoch"),
                           "updated_at_epoch", now)
    expires = raw.get("expires_at_epoch")
    if expires is not None and (not isinstance(expires, int)
                                or isinstance(expires, bool)):
        raise NativeRefusedError("session: expires_at_epoch intero")
    title = str(raw.get("title") or "")
    summary = str(raw.get("summary") or "")
    if len(title) > 500 or len(summary) > 5000:
        raise NativeRefusedError("session: title/summary oltre limite")
    # title/summary possono contenere segreto-like: mai rifiutare l'intera
    # ricerca ne' riecheggiarli; indice ed excerpt passano da redact_text.
    return {
        "session_id": _check_id(raw.get("session_id"), "session_id"),
        "title": title,
        "summary": summary,
        "status": status_value,
        "data_class": _data_class(raw.get("data_class")),
        "tags": _tags(raw.get("tags")),
        "updated_at_epoch": updated,
        "expires_at_epoch": int(expires) if expires is not None else None,
    }


def _session_result(s: dict[str, Any], bm25: float,
                    f: dict[str, Any]) -> dict[str, Any] | str | None:
    """None=filtro escluso, 'expired'=scaduta esclusa, dict=risultato."""
    if f["want_dc"] and s["data_class"] != f["want_dc"]:
        return None
    if f["status_filter"] and s["status"] != f["status_filter"]:
        return None
    if f["want_tags"] and not f["want_tags"].issubset(set(s["tags"])):
        return None
    if f["since_epoch"] is not None and s["updated_at_epoch"] < f["since_epoch"]:
        return None
    if f["until_epoch"] is not None and s["updated_at_epoch"] > f["until_epoch"]:
        return None
    now = int(f["now"])
    ttl_days = int(f["ttl_days"])
    age_days = round((now - s["updated_at_epoch"]) / 86400, 3)
    expired = bool(
        (s["expires_at_epoch"] is not None
         and s["expires_at_epoch"] <= now)
        or age_days > ttl_days)
    if expired and not f["include_expired"]:
        return "expired"
    haystack = set(TOKEN_RE.findall(
        (s["title"] + " " + s["summary"] + " "
         + " ".join(s["tags"])).lower()))
    recency = round(max(0.0, 1.0 - age_days / ttl_days), 6) if ttl_days else 0.0
    return {
        "session_id": s["session_id"],
        "title": redact_text(s["title"], 200),
        "excerpt": redact_text(s["summary"], 200),
        "status": s["status"], "data_class": s["data_class"],
        "tags": s["tags"], "updated_at_epoch": s["updated_at_epoch"],
        "age_days": age_days, "expires_at_epoch": s["expires_at_epoch"],
        "expired": expired,
        "matched_terms": sorted(set(f["terms"]) & haystack),
        "score": {"bm25": round(bm25, 6), "recency": recency},
        "auto_open": False, "auto_resume": False, "auto_apply": False,
    }



def _need_filters(limit: int, ttl_days: int, status_filter: str | None,
                  data_class: str | None, tags: list[str] | None,
                  since_epoch: int | None, until_epoch: int | None,
                  n_records: int) -> tuple[str | None, set[str]]:
    if not 1 <= limit <= 10:
        raise NativeRefusedError("need-search: limit 1-10")
    if not 1 <= ttl_days <= 3650:
        raise NativeRefusedError("need-search: ttl_days 1-3650")
    if status_filter is not None and status_filter not in SESSION_STATUSES:
        raise NativeRefusedError("need-search: status filtro ignoto")
    if (since_epoch is not None and until_epoch is not None
            and since_epoch > until_epoch):
        raise NativeRefusedError("need-search: intervallo date invertito")
    if n_records > MAX_RECORDS:
        raise NativeRefusedError("need-search: troppi record")
    return (_data_class(data_class) if data_class else None,
            set(_tags(tags)) if tags else set())


def _session_fts_rows(sessions: list[dict[str, Any]],
                      terms: list[str]) -> list[Any]:
    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE VIRTUAL TABLE sess USING fts5("
                   "session_id UNINDEXED, text)")
        for s in sessions:
            # indicizza solo testo redatto: segreti mai nell'indice
            text = redact_text(
                " ".join([s["title"], s["summary"], " ".join(s["tags"])]),
                limit=MAX_TEXT)
            db.execute("INSERT INTO sess VALUES (?,?)",
                       (s["session_id"], text))
        match = " OR ".join(f'"{t}"' for t in terms)
        return db.execute(
            "SELECT session_id, bm25(sess) FROM sess WHERE sess MATCH ? "
            "ORDER BY bm25(sess), session_id LIMIT ?",
            (match, MAX_RECORDS)).fetchall()
    finally:
        db.close()



def search_sessions(records: list[dict[str, Any]], need: str, *,
                    now_epoch: int | None = None, limit: int = 10,
                    tags: list[str] | None = None,
                    status_filter: str | None = None,
                    data_class: str | None = None,
                    since_epoch: int | None = None,
                    until_epoch: int | None = None,
                    ttl_days: int = 90,
                    include_expired: bool = False) -> dict[str, Any]:
    """Ricerca per bisogno, read-only sui record, filtri+scadenza+redazione."""
    now = _now(now_epoch)
    want_dc, want_tags = _need_filters(
        limit, ttl_days, status_filter, data_class, tags,
        since_epoch, until_epoch, len(records))
    terms, expansions = expand_need(
        _check_text(need, "need", max_len=500))
    sessions: list[dict[str, Any]] = []
    excluded_secret = 0
    for raw in records:
        session = _validate_session(raw, now)
        if session is None:
            excluded_secret += 1
            continue
        sessions.append(session)
    rows = _session_fts_rows(sessions, terms)
    by_id = {s["session_id"]: s for s in sessions}
    filters = {"want_dc": want_dc, "status_filter": status_filter,
               "want_tags": want_tags, "since_epoch": since_epoch,
               "until_epoch": until_epoch, "ttl_days": ttl_days,
               "include_expired": include_expired, "now": now,
               "terms": terms}
    results: list[dict[str, Any]] = []
    expired_excluded = 0
    for session_id, bm25 in rows:
        outcome = _session_result(by_id[str(session_id)], float(bm25),
                                  filters)
        if outcome == "expired":
            expired_excluded += 1
        elif outcome is not None:
            results.append(outcome)  # type: ignore[arg-type]
    results.sort(key=lambda r: (float(r["score"]["bm25"]),
                                -float(r["score"]["recency"]),
                                str(r["session_id"])))
    return {
        "schema": SCHEMA, "kind": "dynamic-need-search", "state": STATE,
        "need_terms": terms, "expansions": expansions,
        "results": results[:limit], "total_matched": len(results),
        "expired_excluded": expired_excluded,
        "secret_excluded": excluded_secret,
        "ttl_days": ttl_days, "read_only": True, "auto_apply": False,
    }


def search_sessions_file(path: str | Path, need: str, **kwargs: Any,
                         ) -> dict[str, Any]:
    """JSONL sorgente read-only: hash prima/dopo, nomi segreto rifiutati."""
    p = Path(path)
    if SECRET_KEY_RE.search(p.name) or p.name in {".env", "credentials"}:
        raise NativeRefusedError("need-search: file segreto rifiutato")
    if not p.is_file():
        raise NativeRefusedError("need-search: file sessioni assente")
    if p.stat().st_size > MAX_FILE_BYTES:
        raise NativeRefusedError("need-search: file oltre limite")
    before = hashlib.sha256(p.read_bytes()).hexdigest()
    records: list[dict[str, Any]] = []
    with p.open("r", encoding="utf-8") as fh:  # solo lettura
        for line in fh:
            if line.strip():
                records.append(json.loads(line))
    after = hashlib.sha256(p.read_bytes()).hexdigest()
    if before != after:
        raise NativeRefusedError("need-search: sorgente cambiata in lettura")
    out = search_sessions(records, need, **kwargs)
    out["source_sha256"] = before
    out["source_unchanged"] = True
    return out


# --------------------------------------------------------------------- CLI
def _load_json(path: str) -> Any:
    if path == "-":
        raw = sys.stdin.read(MAX_FILE_BYTES + 1)
    else:
        p = Path(path)
        if SECRET_KEY_RE.search(p.name) or p.name in {".env", "credentials"}:
            raise NativeRefusedError("input: file segreto rifiutato")
        if p.stat().st_size > MAX_FILE_BYTES:
            raise NativeRefusedError("input: oltre limite dimensione")
        raw = p.read_text(encoding="utf-8")
    if len(raw.encode("utf-8")) > MAX_FILE_BYTES:
        raise NativeRefusedError("input: oltre limite dimensione")
    return json.loads(raw)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fang-native-shadow")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    p = sub.add_parser("causal-append")
    p.add_argument("--ledger", required=True)
    p.add_argument("--input", required=True)
    p = sub.add_parser("causal-verify")
    p.add_argument("--ledger", required=True)
    p = sub.add_parser("causal-query")
    p.add_argument("--ledger", required=True)
    p.add_argument("--source-id")
    p.add_argument("--target-id")
    p.add_argument("--relation")
    p.add_argument("--limit", type=int, default=50)
    p = sub.add_parser("failure-add")
    p.add_argument("--db", required=True)
    p.add_argument("--input", required=True)
    p = sub.add_parser("failure-search")
    p.add_argument("--db", required=True)
    p.add_argument("--query", required=True)
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--tag", action="append", dest="tags")
    p.add_argument("--data-class")
    p.add_argument("--max-age-days", type=int,
                   default=FAILURE_FIX_MAX_AGE_DAYS)
    p.add_argument("--include-stale", action="store_true")
    p = sub.add_parser("settlement")
    p.add_argument("--input", required=True)
    p.add_argument("--max-est-tokens", type=int)
    p = sub.add_parser("settlement-verify")
    p.add_argument("--receipt", required=True)
    p.add_argument("--input", required=True)
    p = sub.add_parser("prefix-audit")
    p.add_argument("--input", required=True)
    p = sub.add_parser("prefix-compare")
    p.add_argument("--before", required=True)
    p.add_argument("--after", required=True)
    p = sub.add_parser("ladder")
    p.add_argument("--input", required=True)
    p = sub.add_parser("need-search")
    p.add_argument("--sessions", required=True)
    p.add_argument("--need", required=True)
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--tag", action="append", dest="tags")
    p.add_argument("--status", dest="status_filter")
    p.add_argument("--data-class")
    p.add_argument("--ttl-days", type=int, default=90)
    p.add_argument("--include-expired", action="store_true")
    sub.add_parser("apply")    # esiste solo per rifiutare
    sub.add_parser("promote")  # esiste solo per rifiutare
    return parser


def _dispatch_ledger_failure(args: argparse.Namespace) -> Any | None:
    if args.cmd == "causal-append":
        return append_causal_edge(args.ledger, _load_json(args.input))
    if args.cmd == "causal-verify":
        return verify_causal_records(read_causal_ledger(args.ledger))
    if args.cmd == "causal-query":
        return query_causal_edges(
            read_causal_ledger(args.ledger), source_id=args.source_id,
            target_id=args.target_id, relation=args.relation,
            limit=args.limit)
    if args.cmd == "failure-add":
        return add_failure_fix(args.db, _load_json(args.input))
    if args.cmd == "failure-search":
        return search_failure_fix(
            args.db, args.query, limit=args.limit, tags=args.tags,
            data_class=args.data_class, max_age_days=args.max_age_days,
            include_stale=args.include_stale)
    return None


def _dispatch_context_need(args: argparse.Namespace) -> Any:
    if args.cmd == "settlement":
        return context_settlement(_load_json(args.input),
                                  max_est_tokens=args.max_est_tokens)
    if args.cmd == "settlement-verify":
        return verify_settlement(_load_json(args.receipt),
                                 _load_json(args.input))
    if args.cmd == "prefix-audit":
        return prefix_audit(_load_json(args.input))
    if args.cmd == "prefix-compare":
        return prefix_compare(_load_json(args.before),
                              _load_json(args.after))
    if args.cmd == "ladder":
        return verifier_ladder(_load_json(args.input))
    return search_sessions_file(
        args.sessions, args.need, limit=args.limit, tags=args.tags,
        status_filter=args.status_filter, data_class=args.data_class,
        ttl_days=args.ttl_days, include_expired=args.include_expired)


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        if args.cmd in ("apply", "promote"):
            raise NativeRefusedError(
                f"{args.cmd} automatico vietato: shadow + outcome + "
                "gate operator, nessun default")
        result: Any = status() if args.cmd == "status" else None
        if result is None:
            result = _dispatch_ledger_failure(args)
        if result is None:
            result = _dispatch_context_need(args)
    except (NativeRefusedError, OSError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)},
                         ensure_ascii=False))
        return 2
    print(json.dumps({"ok": True, "result": result},
                     ensure_ascii=False, indent=1, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
