#!/usr/bin/env python3
"""FangBridge Policy Engine — TOML via tomllib, fail-closed, wildcard + time_window.

F1-05: parsing standard, schema/types validati, policy malformata NON autorizza,
default deny conservato, time_window con supporto finestre overnight.
"""

import json
import os
from datetime import datetime
from fnmatch import fnmatch

import tomllib

CONFIG_PATH = os.path.expanduser("~/.deepseek/policy.toml")


def _in_window(now, tw):
    """tw = 'HH:MM,HH:MM'. Supporta finestre overnight (start > end)."""
    if not tw or "," not in tw:
        return True  # nessuna finestra = sempre attiva
    start, end = (x.strip() for x in tw.split(",", 1))
    if start <= end:
        return start <= now <= end
    # overnight: es. 22:00,06:00
    return now >= start or now <= end


def _audit(decisione, tool, regola=""):
    try:
        import time as _t

        log = os.path.expanduser("~/.deepseek/logs/negation-audit.jsonl")
        os.makedirs(os.path.dirname(log), exist_ok=True)
        if os.path.exists(log) and os.path.getsize(log) > 5 * 1024 * 1024:
            os.replace(log, log + ".1")
        rec = {
            "ts": _t.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "livello": "L3",
            "canale": "remoto",
            "tool": tool,
            "decisione": decisione,
            "regola": regola,
            "sessione": "",
        }
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


class PolicyEngine:
    def __init__(self, path=CONFIG_PATH):
        self.rules = []
        self.load_error = None
        self.source = path
        self._load(path)

    def _load(self, path):
        if not os.path.exists(path):
            self.load_error = "policy file missing"
            self.rules = []
            return
        try:
            with open(path, "rb") as f:
                data = tomllib.load(f)
            rules = data.get("rules")
            if not isinstance(rules, list):
                raise ValueError("'rules' non è un array di tabelle")
            # validazione campi e tipi
            for r in rules:
                if not isinstance(r, dict):
                    raise ValueError("rule non è una tabella")
                action = r.get("action")
                if action not in ("allow", "deny"):
                    raise ValueError(f"action non valida: {action!r}")
                if "time_window" in r and not isinstance(r["time_window"], str):
                    raise ValueError("time_window deve essere stringa 'HH:MM,HH:MM'")
            self.rules = rules
            self.load_error = None
        except Exception as e:
            # fail-closed: policy malformata o mancante → nessuna regola → default deny
            self.load_error = str(e)
            self.rules = []

    def check(self, agent, tool, scope="*"):
        if self.load_error:
            _audit("deny", tool, "policy-unavailable")
            return {
                "allowed": False,
                "reason": f"policy unavailable: {self.load_error}",
            }
        now = datetime.now().strftime("%H:%M")
        for r in self.rules:
            a_ok = fnmatch(agent, r.get("agent", "*"))
            t_ok = fnmatch(tool, r.get("tool", "*"))
            s_ok = fnmatch(scope, r.get("scope", "*"))
            if a_ok and t_ok and s_ok:
                if not _in_window(now, r.get("time_window")):
                    continue
                _audit(
                    "allow" if r.get("action") == "allow" else "deny",
                    tool,
                    str(r.get("tool", "")),
                )
                return {
                    "allowed": r.get("action") == "allow",
                    "reason": f"rule match action={r.get('action')}",
                }
        _audit("deny", tool, "default-deny")
        return {"allowed": False, "reason": "default deny"}

    def stats(self):
        return {
            "rules": len(self.rules),
            "load_error": self.load_error,
            "source": self.source,
        }


policy = PolicyEngine()


def handle(req: dict) -> dict:
    global policy
    m = req.get("method", "")
    rid = req.get("id", 0)
    p = req.get("params", {})
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "policy_check",
                        "description": "Check agent action (wildcard + time_window)",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "agent": {"type": "string"},
                                "tool": {"type": "string"},
                                "scope": {"type": "string"},
                            },
                            "required": ["agent", "tool"],
                        },
                    },
                    {
                        "name": "policy_reload",
                        "description": "Reload policy (fail-closed su errore)",
                        "inputSchema": {"type": "object"},
                    },
                ]
            },
        }
    elif m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        if t == "policy_check":
            r = policy.check(a.get("agent", ""), a.get("tool", ""), a.get("scope", "*"))
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {"content": [{"type": "text", "text": json.dumps(r)}]},
            }
        elif t == "policy_reload":
            policy = PolicyEngine()
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "reloaded": policy.load_error is None,
                                    "stats": policy.stats(),
                                }
                            ),
                        }
                    ]
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": rid,
        "error": {"code": -32601, "message": "Not found"},
    }


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
