"""Fase88 gap misurati Kokoro/code intelligence, nessuna installazione."""
from __future__ import annotations
import json,shutil
from pathlib import Path
from collections.abc import Callable
from typing import Any
ROOT=Path(__file__).resolve().parents[2]
def gap_report(root: Path = ROOT, which: Callable[[str], str | None] = shutil.which) -> dict[str, Any]:
    p1=json.loads((root/"config/p1-gate-registry.json").read_text())["candidates"]
    by={c["id"]:c for c in p1}; out=[]
    for cid,cmd in (("kokoro","kokoro"),("diffci","diffci"),("serena","serena"),("jscpd","jscpd"),("markitdown","markitdown")):
        c=by.get(cid,{}); isolated={"kokoro":Path.home()/".local/share/fangbridge/p1/kokoro/venv/bin/kokoro",
          "diffci":Path.home()/".local/share/fangbridge/p1/diffci-0.3.105/node_modules/.bin/diffci",
          "serena":Path.home()/".local/share/fangbridge/p1/serena-2.1.0/venv/bin/serena",
          "jscpd":Path.home()/".local/share/fangbridge/p1/jscpd-5.4.4/node_modules/.bin/jscpd",
          "markitdown":Path.home()/".local/share/fangbridge/p1/markitdown-0.1.10/venv/bin/markitdown"}
        installed=bool(which(cmd)) or isolated.get(cid,Path("/nonexistent")).exists()
        out.append({"id":cid,"installed":installed,"status":c.get("status","not_registered"),
          "gate":c.get("gate","misurare RAM/schema/valore prima installazione"),
          "decision":"opt_in" if installed and c.get("status")=="opt_in" else "blocked_or_gap",
          "install":"isolato pin/hash fuori repo; mai core/daemon/default"})
    return {"gaps":out,"resident_daemon":False,"codebase_memory_default":True}
