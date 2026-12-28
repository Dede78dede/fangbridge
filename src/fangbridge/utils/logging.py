"""FangBridge structured logging — shim compatibile su ``fang_log`` (Fase 37).

API storica preservata (init_logger/set_level/set_uuid/debug/info/warn/
error/log_stats, file ``~/.deepseek/logs/<server>.json.log``), ma i
record passano dalla facciata ``fang_log``: campi fissi
ts/level/event/component/session, extra sanitizzati, zero segreti/prompt.
Il messaggio libero storico diventa lo slug ``event`` (mai testo libero
nel log: un prompt passato per errore come messaggio non viene scritto).
Fix Fase 37: il filtro livelli storico era invertito (con default INFO
scartava WARNING/ERROR); ora WARNING/ERROR passano sempre con INFO.
Nuovo codice: usare direttamente ``fangbridge.utils.fang_log``.
"""
from __future__ import annotations

import json
import os
from typing import Any

from fangbridge.utils import fang_log

LOG_DIR = os.path.expanduser("~/.deepseek/logs")
LEVELS = {"DEBUG": 0, "INFO": 1, "WARNING": 2, "ERROR": 3}

_current_level = LEVELS.get(os.environ.get("FB_LOG_LEVEL", "INFO").upper(), 1)
_uuid: str | None = None
_server: str = "fangbridge"


def set_level(level: str) -> None:
    global _current_level
    _current_level = LEVELS.get(level.upper(), 1)


def set_uuid(uid: str) -> None:
    global _uuid
    _uuid = uid


def get_uuid() -> str | None:
    return _uuid


def init_logger(server_name: str) -> None:
    global _server
    _server = server_name


def _log(level: str, message: str, **extra: Any) -> None:
    if LEVELS.get(level, 9) < _current_level:
        return
    fields = dict(extra)
    if level in ("WARNING", "ERROR"):
        try:
            with open("/proc/meminfo", encoding="utf-8") as mf:
                for line in mf:
                    if "MemAvailable" in line:
                        fields.setdefault("ram_free_kb", int(line.split()[1]))
                        break
        except Exception:  # noqa: BLE001 - metadato opzionale
            pass
    record = fang_log.build_record(
        level, message, _server, session=_uuid or "", fields=fields)
    # Compatibilita' lettori storici: alias server/message-slug.
    record["server"] = record["component"]
    record["message"] = record["event"]
    # Il file storico per-server resta la destinazione; force=True perche'
    # il filtro livelli e' gia' applicato qui sopra (niente doppio filtro).
    fang_log.emit(record, path=os.path.join(LOG_DIR, f"{_server}.json.log"),
                  force=True)


def debug(message: str, **extra: Any) -> None:
    _log("DEBUG", message, **extra)


def info(message: str, **extra: Any) -> None:
    _log("INFO", message, **extra)


def warn(message: str, **extra: Any) -> None:
    _log("WARNING", message, **extra)


def error(message: str, **extra: Any) -> None:
    _log("ERROR", message, **extra)


def log_stats(server_name: str | None = None) -> dict[str, Any]:
    """Statistiche conteggi per livello dal file storico del server."""
    name = server_name or _server
    log_file = os.path.join(LOG_DIR, f"{name}.json.log")
    if not os.path.exists(log_file):
        return {"server": name, "entries": 0}
    try:
        with open(log_file, encoding="utf-8") as f:
            lines = f.readlines()
        levels: dict[str, int] = {}
        for line in lines:
            try:
                entry = json.loads(line)
                lv = str(entry.get("level", "?"))
                levels[lv] = levels.get(lv, 0) + 1
            except Exception:  # noqa: BLE001 - riga illeggibile saltata
                pass
        return {"server": name, "entries": len(lines), "levels": levels}
    except Exception:  # noqa: BLE001 - statistiche fail-open
        return {"server": name, "entries": 0}
