"""Fase 37 — facciata log JSONL core FangBridge (stdlib-only).

Un solo formato per il core: ogni record ha i campi fissi
``ts, level, event, component, session`` (in quest'ordine) seguiti da
campi extra sanitizzati. Destinazione: stderr per default (mai stdout:
i server MCP stdio lo usano per il protocollo; per le unit systemd
stderr finisce in journald), oppure file con ``FANG_LOG_FILE`` /
parametro ``path`` (creato 0600, directory 0700 se creata da qui).

Regola anti-segreti/prompt (gate roadmap 51, verificata da test
canarino): le chiavi sensibili (secret/token/password/prompt/content/
message/...) sono redatte, i valori stringa sono ripuliti dai pattern
di segreto noti (sk-..., Bearer, ghp_..., JWT, credenziali in URL,
chiavi private) e troncati. ``event``/``component``/``session`` sono
identificatori, non testo libero: vengono ridotti a slug sicuri.
Il logging e' fail-open: non solleva mai, un log rotto non deve
rompere il componente che lo emette. structlog resta fuori: introdurlo
ovunque violerebbe la decisione stdlib-only (report 51 §2.2).
"""
from __future__ import annotations

import json
import os
import re
import sys
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TextIO

LEVELS: dict[str, int] = {"DEBUG": 10, "INFO": 20, "WARNING": 30, "ERROR": 40, "CRITICAL": 50}
REDACTED = "[redacted]"
MAX_STR = 240
MAX_DEPTH = 3
MAX_ITEMS = 20

# Chiavi il cui valore non deve mai finire in un log (match per sottostringa
# sul nome normalizzato). "prompt"/"content"/"message" coprono il gate
# zero-prompt; token/secret/key/password il gate zero-segreti.
_SENSITIVE_KEYS = (
    "secret", "token", "password", "passwd", "api_key", "apikey", "auth",
    "credential", "private_key", "prompt", "content", "message", "input_text",
    "output_text", "completion", "cookie", "session_key", "bearer",
)
# Eccezioni esplicite: nomi che contengono una sottostringa sensibile ma
# sono conteggi/metadati innocui gia' usati in telemetria core.
_SAFE_KEYS = frozenset({
    "input_tokens", "output_tokens", "cache_hit_tokens", "prompt_tokens",
    "completion_tokens", "total_tokens", "token_count", "tool_calls",
})

_SECRET_PATTERNS = [
    re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{8,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{16,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9\-]{8,}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(://)[^/@\s:]+:[^/@\s]+@"),
    # Token credential-like con keyword incorporata (es. CANARY-SECRET-9f27):
    # la parola nuda ("token" in una sintesi) resta, il valore composto no.
    re.compile(r"(?i)[A-Za-z0-9_\-]*(?:secret|password|passwd|api[_-]?key|"
               r"access[_-]?token|prompt)[-_][A-Za-z0-9\-_]{3,}"),
]
_SLUG_RE = re.compile(r"[^a-z0-9_.\-]+")
_lock = threading.Lock()


def _is_sensitive_key(key: str) -> bool:
    norm = key.strip().lower().replace("-", "_").replace(" ", "_")
    if norm in _SAFE_KEYS:
        return False
    return any(part in norm for part in _SENSITIVE_KEYS)


def scrub_text(value: str) -> str:
    """Ripulisce una stringa dai pattern di segreto e la tronca."""
    out = value
    for pat in _SECRET_PATTERNS:
        out = pat.sub(REDACTED if pat.groups == 0 else r"\1" + REDACTED + "@", out)
    if len(out) > MAX_STR:
        out = out[:MAX_STR] + "…"
    return out


def _slug(value: object, fallback: str, max_len: int = 64) -> str:
    text = scrub_text(str(value or "")).strip().lower()
    text = _SLUG_RE.sub("_", text).strip("_.-")[:max_len].strip("_.-")
    return text or fallback


def sanitize(value: Any, _depth: int = 0) -> Any:
    """Rende un valore extra sicuro da loggare (ricorsivo, limitato)."""
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        return scrub_text(value)
    if _depth >= MAX_DEPTH:
        return f"<{type(value).__name__}>"
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for k, v in list(value.items())[:MAX_ITEMS]:
            key = str(k)[:64]
            out[key] = REDACTED if _is_sensitive_key(key) else sanitize(v, _depth + 1)
        return out
    if isinstance(value, (list, tuple)):
        return [sanitize(v, _depth + 1) for v in list(value)[:MAX_ITEMS]]
    return f"<{type(value).__name__}>"


def build_record(level: str, event: str, component: str,
                 session: str = "", fields: dict[str, Any] | None = None) -> dict[str, Any]:
    """Record con campi fissi ts/level/event/component/session + extra sanitizzati."""
    lvl = level.strip().upper()
    if lvl not in LEVELS:
        lvl = "INFO"
    record: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "level": lvl,
        "event": _slug(event, "event"),
        "component": _slug(component, "fangbridge"),
        "session": _slug(session, "", max_len=64) if session else "",
    }
    for key, val in (fields or {}).items():
        name = str(key).strip()
        if not name or name in record:
            continue  # i campi fissi non sono sovrascrivibili
        record[name] = REDACTED if _is_sensitive_key(name) else sanitize(val)
    return record


def _min_level() -> int:
    return LEVELS.get(os.environ.get("FANG_LOG_LEVEL", "INFO").strip().upper(), 20)


def _append_file(path: Path, line: str) -> None:
    parent = path.parent
    if not parent.exists():
        parent.mkdir(parents=True, mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, (line + "\n").encode("utf-8", "replace"))
    finally:
        os.close(fd)


def emit(record: dict[str, Any], path: str | Path | None = None,
         stream: TextIO | None = None, force: bool = False) -> bool:
    """Scrive un record JSONL su file (0600) o stderr. Fail-open, mai solleva.

    ``force`` salta il filtro FANG_LOG_LEVEL per chi filtra gia' a monte
    (shim logging storico, audit, observer: record da non perdere).
    """
    try:
        if not force and LEVELS.get(str(record.get("level", "INFO")), 20) < _min_level():
            return False
        line = json.dumps(record, ensure_ascii=False, default=str)
        target = path if path is not None else os.environ.get("FANG_LOG_FILE") or None
        with _lock:
            if target is not None:
                _append_file(Path(target).expanduser(), line)
            else:
                (stream or sys.stderr).write(line + "\n")
                (stream or sys.stderr).flush()
        return True
    except Exception:  # noqa: BLE001 - logging fail-open dichiarato
        return False


def log_event(level: str, event: str, component: str, session: str = "",
              path: str | Path | None = None, **fields: Any) -> dict[str, Any]:
    """Costruisce ed emette un record; restituisce il record (per test/audit)."""
    record = build_record(level, event, component, session, fields)
    emit(record, path=path)
    return record


class Logger:
    """Logger per componente: ``get_logger("gateway").info("started", port=4201)``."""

    def __init__(self, component: str, session: str = "",
                 path: str | Path | None = None) -> None:
        self.component = component
        self.session = session
        self.path = path

    def _emit(self, level: str, event: str, fields: dict[str, Any]) -> dict[str, Any]:
        record = build_record(level, event, self.component, self.session, fields)
        emit(record, path=self.path)
        return record

    def debug(self, event: str, **fields: Any) -> dict[str, Any]:
        return self._emit("DEBUG", event, fields)

    def info(self, event: str, **fields: Any) -> dict[str, Any]:
        return self._emit("INFO", event, fields)

    def warning(self, event: str, **fields: Any) -> dict[str, Any]:
        return self._emit("WARNING", event, fields)

    def error(self, event: str, **fields: Any) -> dict[str, Any]:
        return self._emit("ERROR", event, fields)


def get_logger(component: str, session: str = "",
               path: str | Path | None = None) -> Logger:
    return Logger(component, session=session, path=path)
