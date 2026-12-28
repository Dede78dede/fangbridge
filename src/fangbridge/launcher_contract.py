"""Fase86 launcher/dashboard read-only contract (loopback, no secondo stato)."""
from __future__ import annotations
import json,socket,subprocess
from pathlib import Path
from typing import Any
from fangbridge.budget_policy import cost_time_gate, load_policy
from fangbridge.discoverability import audit as discover_audit
ROOT=Path(__file__).resolve().parents[2]
PROFILES={"controllato":"ask","libero":"full-access","osservazione":"plan"}
def port_busy(port: int = 7878) -> bool:
    s=socket.socket(); s.settimeout(.3)
    try: return s.connect_ex(("127.0.0.1",int(port)))==0
    finally: s.close()
def contract(profile: str = "controllato", port: int = 7878, workspace: str | Path | None = None, version: str = "unknown", busy: bool | None = None) -> dict[str, Any]:
    if profile not in PROFILES: raise ValueError("profilo non valido")
    return {"schema":"fangbridge.launcher-contract/1","profile":profile,"permission_mode":PROFILES[profile],
      "bind":"127.0.0.1","port":int(port),"url":f"http://127.0.0.1:{int(port)}/",
      "workspace":str(workspace or ROOT),"codewhale_version":version,
      "port_busy":port_busy(port) if busy is None else bool(busy),
      "security":{"lan":False,"token_in_argv":False,"token_in_url":False,"daemon":False,"second_agent_state":False},
      "cost_time":cost_time_gate(load_policy(),provider="deepseek",model="deepseek-v4-pro"),
      "close":"Ctrl-C nel terminale launcher"}
def dashboard(root: Path = ROOT, **kw: Any) -> dict[str, Any]:
    states: dict[str, int] = {}
    for c in json.loads((root/"config/component-state.json").read_text())["components"]:
        states[c["state"]]=states.get(c["state"],0)+1
    return {"contract":contract(workspace=root,**kw),"component_states":states,
      "discovery":discover_audit(root),"read_only":True,
      "panels":["budget","component-state","doctor","catalogo","observability"]}
