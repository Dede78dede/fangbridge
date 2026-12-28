"""Coerenza leggera in processo — digest, epoch monotono, stale check, decision record.

Fase 58 micro3 C1. Sola stdlib, tipizzato (bundle mypy strict, python 3.13),
nessun wiring runtime: questo modulo è una libreria in-process usata dai test e
da ``scripts/fang-coherence-check`` (sola lettura). Nessuna dipendenza terza.

Componenti:
- digest sha256 deterministici: file, config (mapping), catalogo (sequenza);
- epoch monotono persistito in JSON fuori repo (default XDG state dir);
- stale check: proiezione (digest registrato) vs sorgente (digest attuale);
- decision record JSONL append-only, schema unico selezione/esclusione/blocco,
  sanitizzato — mai prompt né segreti.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

__all__ = [
    "Verdict",
    "DecisionRecord",
    "Projection",
    "StaleResult",
    "DEFAULT_EPOCH_PATH",
    "DEFAULT_PROJECTION_PATH",
    "file_digest",
    "config_digest",
    "catalog_digest",
    "source_digest",
    "read_epoch",
    "write_epoch",
    "bump_epoch",
    "read_projection",
    "write_projection",
    "check_stale",
    "record_to_dict",
    "record_from_dict",
    "append_record",
    "read_records",
]

# ── percorsi di stato (fuori repo, XDG) ────────────────────────────────────
_STATE_HOME = os.environ.get("XDG_STATE_HOME")
_STATE_DIR = Path(_STATE_HOME) if _STATE_HOME else Path.home() / ".local" / "state"
DEFAULT_EPOCH_PATH = _STATE_DIR / "fangbridge" / "coherence-epoch.json"
DEFAULT_PROJECTION_PATH = _STATE_DIR / "fangbridge" / "coherence-projection.json"


# ── digest sha256 ──────────────────────────────────────────────────────────
def file_digest(path: str | Path) -> str:
    """sha256 esadecimale dei byte di un file."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _canonical(data: object) -> bytes:
    """Serializzazione canonica determinista (chiavi ordinate, nessuno spazio)."""
    text = json.dumps(
        data,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=repr,
    )
    return text.encode("utf-8")


def config_digest(mapping: Mapping[str, object]) -> str:
    """sha256 di una config come mapping (ordine chiavi irrilevante)."""
    return hashlib.sha256(_canonical(dict(mapping))).hexdigest()


def catalog_digest(entries: Iterable[object]) -> str:
    """sha256 di un catalogo come sequenza ordinata di voci."""
    return hashlib.sha256(_canonical(list(entries))).hexdigest()


def source_digest(catalog_path: str | Path, config_path: str | Path) -> str:
    """Digest composito sorgente = sha256(file_digest(catalog) + file_digest(config))."""
    parts = (file_digest(catalog_path), file_digest(config_path))
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


# ── epoch monotono (JSON fuori repo) ───────────────────────────────────────
def _atomic_write(path: Path, text: str) -> None:
    """Scrittura atomica: file temporaneo + rename nello stesso filesystem."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def read_epoch(path: str | Path = DEFAULT_EPOCH_PATH) -> int:
    """Epoch attuale; 0 se assente/illeggibile/malformato (fail-closed)."""
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError:
        return 0
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return 0
    if not isinstance(data, dict):
        return 0
    epoch = data.get("epoch")
    if isinstance(epoch, bool):
        return 0
    if isinstance(epoch, int) and epoch >= 0:
        return epoch
    if isinstance(epoch, float) and epoch >= 0 and epoch.is_integer():
        return int(epoch)
    return 0


def write_epoch(path: str | Path, epoch: int, ts: float | None = None) -> int:
    """Persiste ``epoch``; garantisce monotonicità (mai scrivere un valore <= attuale)."""
    p = Path(path)
    current = read_epoch(p)
    if epoch <= current:
        return current
    payload = {"epoch": epoch, "ts": ts if ts is not None else time.time()}
    _atomic_write(p, json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n")
    return epoch


def bump_epoch(path: str | Path = DEFAULT_EPOCH_PATH) -> int:
    """Incrementa l'epoch monotono, lo persiste e ritorna il nuovo valore."""
    return write_epoch(path, read_epoch(path) + 1)


# ── stale check: proiezione vs sorgente ────────────────────────────────────
@dataclass(frozen=True, slots=True)
class Projection:
    """Proiezione registrata di una sorgente (digest + epoch di registrazione)."""

    digest: str
    epoch: int
    kind: str
    ts: float


@dataclass(frozen=True, slots=True)
class StaleResult:
    """Esito dello stale check proiezione vs sorgente."""

    stale: bool
    reason: str
    source_digest: str
    projected_digest: str | None
    epoch: int


def read_projection(path: str | Path = DEFAULT_PROJECTION_PATH) -> Projection | None:
    """Legge la proiezione persistita; ``None`` se assente/malformata."""
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    digest = data.get("digest")
    if not isinstance(digest, str) or not digest:
        return None
    epoch = data.get("epoch")
    if isinstance(epoch, bool) or not isinstance(epoch, int):
        return None
    kind = data.get("kind")
    ts = data.get("ts")
    return Projection(
        digest=digest,
        epoch=epoch,
        kind=kind if isinstance(kind, str) else "source",
        ts=float(ts) if isinstance(ts, (int, float)) and not isinstance(ts, bool) else 0.0,
    )


def write_projection(path: str | Path, projection: Projection) -> None:
    """Persiste una proiezione (sovrascrittura atomica)."""
    payload: dict[str, object] = {
        "digest": projection.digest,
        "epoch": projection.epoch,
        "kind": projection.kind,
        "ts": projection.ts,
    }
    _atomic_write(Path(path), json.dumps(payload, sort_keys=True, separators=(",", ":")) + "\n")


def check_stale(source_digest: str, projection: Projection | None) -> StaleResult:
    """Confronta proiezione vs sorgente: stale se assente o digest divergente."""
    if projection is None:
        return StaleResult(True, "proiezione assente", source_digest, None, 0)
    if projection.digest != source_digest:
        return StaleResult(
            True,
            "digest divergente: la sorgente è cambiata rispetto alla proiezione",
            source_digest,
            projection.digest,
            projection.epoch,
        )
    return StaleResult(False, "coerente", source_digest, projection.digest, projection.epoch)


# ── decision record JSONL (append-only, schema unico, sanitizzato) ─────────
class Verdict(StrEnum):
    """Schema unico selezione/esclusione/blocco."""

    SELECTION = "selection"   # selezione: capability ammessa
    EXCLUSION = "exclusion"   # esclusione: non ammessa (riattivabile)
    BLOCK = "block"           # blocco: ammessa solo con gate/blocco esplicito


_VERDICTS: dict[str, Verdict] = {
    v.value: v for v in (Verdict.SELECTION, Verdict.EXCLUSION, Verdict.BLOCK)
}

_SECRET_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"(?i)\b(api[_-]?key|apikey|token|secret|password|passwd|authorization|"
        r"bearer|client[_-]?secret|authtoken)\b\s*[:=]\s*[^\s,;\"']+"
    ),
    re.compile(r"sk-(?:proj-)?[A-Za-z0-9_\-]{8,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)


def _redact(text: str) -> str:
    out = text
    for pattern in _SECRET_PATTERNS:
        out = pattern.sub("[REDACTED]", out)
    return out


@dataclass(frozen=True, slots=True)
class DecisionRecord:
    """Record decisionale: schema unico per i tre verdetti. Mai prompt/segreti."""

    ts: float
    capability: str
    verdict: Verdict
    reason: str
    rule: str
    scope: str
    card_hash: str
    policy_hash: str
    outcome: str | None = None


def record_to_dict(record: DecisionRecord) -> dict[str, object]:
    """Serializza un record (outcome incluso solo se presente)."""
    payload: dict[str, object] = {
        "ts": record.ts,
        "capability": record.capability,
        "verdict": record.verdict.value,
        "reason": record.reason,
        "rule": record.rule,
        "scope": record.scope,
        "card_hash": record.card_hash,
        "policy_hash": record.policy_hash,
    }
    if record.outcome is not None:
        payload["outcome"] = record.outcome
    return payload


def record_from_dict(obj: object) -> DecisionRecord:
    """Valida e ricostruisce un record da un oggetto JSON. Solleva ``ValueError``."""
    if not isinstance(obj, dict):
        raise ValueError("record: atteso oggetto JSON")

    def _text(name: str) -> str:
        value = obj.get(name)
        if not isinstance(value, str):
            raise ValueError(f"record: campo {name!r} mancante o non stringa")
        return value

    ts = obj.get("ts")
    if isinstance(ts, bool) or not isinstance(ts, (int, float)):
        raise ValueError("record: campo 'ts' mancante o non numerico")
    verdict_raw = obj.get("verdict")
    if not isinstance(verdict_raw, str):
        raise ValueError("record: campo 'verdict' mancante o non stringa")
    try:
        verdict = _VERDICTS[verdict_raw]
    except KeyError as exc:
        raise ValueError(f"record: verdict sconosciuto {verdict_raw!r}") from exc
    outcome = obj.get("outcome")
    return DecisionRecord(
        ts=float(ts),
        capability=_text("capability"),
        verdict=verdict,
        reason=_text("reason"),
        rule=_text("rule"),
        scope=_text("scope"),
        card_hash=_text("card_hash"),
        policy_hash=_text("policy_hash"),
        outcome=outcome if isinstance(outcome, str) else None,
    )


def append_record(
    path: str | Path,
    capability: str,
    verdict: Verdict,
    reason: str,
    rule: str,
    scope: str,
    card_hash: str,
    policy_hash: str,
    outcome: str | None = None,
    ts: float | None = None,
) -> DecisionRecord:
    """Appende un decision record sanitizzato (append-only, JSONL).

    I campi testuali (capability/reason/rule/scope) sono sanitizzati: nessun
    segreto né prompt sopravvive. ``card_hash``/``policy_hash`` sono digest
    esadecimali; ``outcome`` è opzionale. Append puro: mai riscritture.
    """
    record = DecisionRecord(
        ts=ts if ts is not None else time.time(),
        capability=_redact(capability),
        verdict=verdict,
        reason=_redact(reason),
        rule=_redact(rule),
        scope=_redact(scope),
        card_hash=card_hash.strip().lower(),
        policy_hash=policy_hash.strip().lower(),
        outcome=outcome,
    )
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(
        record_to_dict(record),
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    with p.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")
    return record


def read_records(path: str | Path) -> list[DecisionRecord]:
    """Legge i record JSONL validi; le righe malformate sono saltate."""
    p = Path(path)
    records: list[DecisionRecord] = []
    try:
        lines = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        return records
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        try:
            records.append(record_from_dict(obj))
        except ValueError:
            continue
    return records
