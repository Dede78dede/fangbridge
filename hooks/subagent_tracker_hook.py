#!/usr/bin/env python3
"""FangBridge Subagent Tracker — observer hook per subagent_spawn/subagent_complete.

I sub-agent girano su modelli a pagamento (deepseek-flash/v4-pro):
questo tracker registra spawn e completamento in turn_usage.jsonl
per la prima visibilita' reale dei loro costi.

Observer: stdout ignorato, exit 0 sempre (fail-open).
Fase 37: record via facciata fang_log (campi fissi + sanitizzazione
ricorsiva di usage); mai prompt/contenuti, solo conteggi/metadati.
"""
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
try:
    from fangbridge.utils import fang_log
except Exception:  # noqa: BLE001 - tracker fail-open senza facciata
    fang_log = None  # type: ignore[assignment]

LOG = os.path.expanduser("~/.deepseek/logs/turn_usage.jsonl")


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    if not isinstance(payload, dict):
        sys.exit(0)

    # Identifica l'evento dal payload
    event = payload.get("event") or payload.get("type", "")
    if "spawn" in event:
        kind = "subagent_spawn"
    elif "complete" in event or "finish" in event:
        kind = "subagent_complete"
    else:
        kind = event or "subagent"

    fields: dict[str, Any] = {
        "agent": payload.get("agent_name") or payload.get("name") or payload.get("agent_id", ""),
        "model": payload.get("model", ""),
        "duration_ms": payload.get("duration_ms", 0),
        "usage": payload.get("usage") or {},
    }
    try:
        if fang_log is not None:
            record = fang_log.build_record(
                "INFO", kind, "subagent-tracker",
                session=str(payload.get("session_id") or payload.get("session") or ""),
                fields=fields)
            fang_log.emit(record, path=LOG, force=True)
        else:
            entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
                     "event": kind, **fields}
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001 - observer fail-open dichiarato
        pass
    sys.exit(0)


if __name__ == "__main__":
    main()
