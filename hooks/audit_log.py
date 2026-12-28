"""Audit JSONL unico decisioni negazione L1/L3. Fail-open: mai sollevare.

Fase 37: i record passano dalla facciata ``fang_log`` (campi fissi
ts/level/event/component/session + sanitizzazione anti-segreti) e
conservano le chiavi storiche livello/canale/tool/decisione/regola/
sessione per i lettori esistenti. Se la facciata non e' importabile,
fallback alla scrittura storica: l'audit del gate non deve mai rompersi.
"""
import json
import sys
import time
from pathlib import Path
from typing import Any

LOG = Path.home() / ".deepseek/logs/negation-audit.jsonl"
MAX_BYTES = 5 * 1024 * 1024

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
try:
    from fangbridge.utils import fang_log
except Exception:  # noqa: BLE001 - fallback storico dichiarato sotto
    fang_log = None  # type: ignore[assignment]


def _rotate() -> None:
    # with_suffix(".jsonl.1") raises ValueError: rotation never happened.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
    from fangbridge.hook_runtime import rotate_if_large
    rotate_if_large(LOG, MAX_BYTES)


def audit(livello: str, canale: str, tool: str, decisione: str,
          regola: str = "", sessione: str = "") -> None:
    try:
        _rotate()
        legacy: dict[str, Any] = {
            "livello": livello, "canale": canale, "tool": tool,
            "decisione": decisione, "regola": regola, "sessione": sessione,
        }
        if fang_log is not None:
            record = fang_log.build_record(
                "WARNING" if decisione in ("deny", "ask") else "INFO",
                f"negation_{decisione or 'decision'}", "negation-audit",
                session=sessione, fields=legacy)
            fang_log.emit(record, path=LOG, force=True)
        else:
            rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **legacy}
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001 - audit fail-open dichiarato, mai bloccare il gate
        pass
