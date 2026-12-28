"""Fase87 sandbox profiles + quota planner deterministico."""
from __future__ import annotations
import json,tomllib
from pathlib import Path
from typing import Any
ROOT=Path(__file__).resolve().parents[2]
def sandbox_profile(name: str, root: Path = ROOT) -> dict[str, Any]:
    d=json.loads((root/"config/sandbox-profiles.json").read_text())
    if name not in d["profiles"]: raise ValueError("profilo sandbox non valido")
    return {"name":name,**d["profiles"][name],"secrets_in_env":False,"rollback":"snapshot/workspace separato"}
def quota_plan(data_class: str = "public", task: str = "explore", used: dict[str, Any] | None = None, root: Path = ROOT) -> dict[str, Any]:
    used={k:max(0,int(v)) for k,v in (used or {}).items() if str(v).lstrip("-").isdigit()}; cfg=tomllib.loads((root/"config/free-pool.toml").read_text())
    if data_class!="public":
        return {"route":"flash" if task=="explore" else "pro","free":[],"reason":"free solo public","retry_max":0,"paid_fallback":False}
    aliases=cfg.get("aliases",{}); names=aliases.get("emergency-public",{}).get("providers",[])
    providers=cfg.get("providers",{}); free=[]
    for n in names:
        q=providers.get(n,{}).get("quota",{}); rpd=q.get("rpd"); u=int(used.get(n,0))
        free.append({"provider":n,"rpm":q.get("rpm"),"rpd":rpd,"used_rpd":u,
          "remaining_rpd":None if rpd is None else max(0,rpd-u),"available":rpd is None or u<rpd})
    avail=[x["provider"] for x in free if x["available"]]
    return {"route":"free" if avail else "flash-or-wait","free":free,"available":avail,
      "reason":"quota free public prima; 429 degrada senza retry storm","retry_max":1,"paid_fallback":False,
      "reset":"dichiarato provider, non assunto","reservation":"reserve prima dispatch, commit success/unknown, release failure certa (gateway_contract.QuotaBook)"}
