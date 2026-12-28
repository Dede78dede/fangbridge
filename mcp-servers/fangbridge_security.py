#!/usr/bin/env python3
"""FangBridge Security — risk model, PolicyEnforcer preventivo, audit trail append-only.

Copre F1-01 (risk model), F1-02 (PolicyEnforcer unico), F1-03 (gate pre-esecuzione,
non post-hoc), F1-04 (audit append-only con redazione segreti).

Principio: classificazione e decisione PRIMA di import/subprocess/rete.
Default deny per operazioni distruttive o privilegiate non esplicitamente consentite.
"""
import json
import os
import re
import threading
import time
import uuid

AUDIT_PATH = os.path.expanduser("~/.deepseek/logs/security_audit.jsonl")
_audit_lock = threading.Lock()

# ─── F1-01: operation risk model ───
RISK_CLASSES = {
    "read":        {"side_effects": False, "destructive": False, "default": "allow"},
    "write":       {"side_effects": True,  "destructive": False, "default": "policy"},
    "destructive": {"side_effects": True,  "destructive": True,  "default": "deny"},
    "privileged":  {"side_effects": True,  "destructive": False, "default": "deny"},
    "external":    {"side_effects": True,  "destructive": False, "default": "policy"},
    "unknown":     {"side_effects": True,  "destructive": True,  "default": "deny"},
}

# Hint lessicali: metadato per classificazione, NON autorizzazione (F1-03).
DESTRUCTIVE_HINTS = (
    "rm -rf", "rm ", "format", "drop table", "delete ", "truncate", "shutdown",
    "reboot", "mkfs", "dd if", "git push --force", "sudo rm", "kill -9",
    "mv /", "chmod -r", "chmod 777", "docker rm", "fdisk", "wipefs",
)

PRIVILEGED_HINTS = ("sudo ", "chown", "chmod", "mount ", "systemctl", "iptables",
                    "ufw ", "passwd", "useradd", "usermod")

# ─── redazione segreti (F1-04) ───
_SECRET_RE = re.compile(
    r'(?i)(api[_-]?key|token|secret|password|passwd|authorization|client_secret|'
    r'authtoken|bearer)'
    r'(\s*[:=]\s*["\']?)([^\s,"\'\]]{6,})'
)
def redact(text):
    if not isinstance(text, str):
        return text
    return _SECRET_RE.sub(r'\1\2<REDACTED>', text)

# ─── F1-04: audit trail append-only ───
def audit_event(event, server=None, tool=None, decision="allow", reason="",
                request_id=None, risk_class=None, trust_level=None, extra=None):
    rec = {
        "ts": time.time(),
        "event": event,
        "decision_id": uuid.uuid4().hex[:12],
        "request_id": request_id,
        "server": server,
        "tool": tool,
        "risk_class": risk_class,
        "trust_level": trust_level,
        "decision": decision,
        "reason": redact(reason),
    }
    if extra is not None:
        rec["extra"] = redact(json.dumps(extra, ensure_ascii=False, default=str))[:500]
    line = json.dumps(rec, ensure_ascii=False, default=str)
    try:
        with _audit_lock:
            with open(AUDIT_PATH, "a") as f:
                f.write(line + "\n")
    except Exception:
        pass  # l'audit non deve mai bloccare il percorso principale
    return rec

# ─── F1-02: PolicyEnforcer preventivo ───
class PolicyEnforcer:
    def __init__(self, policy=None):
        self._policy = policy  # oggetto con check(agent, tool) -> {allowed, reason}

    WRITE_SERVERS = {"fangbridge-shell", "fangbridge-apt", "fangbridge-os", "fangbridge-android"}
    EXTERNAL_SERVERS = {"llm-gateway", "fangbridge-websearch", "fangbridge-web-utils"}
    READ_SERVERS = {"meta-router", "fangbridge-arxiv", "fangbridge-rag", "fangbridge-sympy", "fangbridge-decide", "fangbridge-mcv"}
    WRITE_HINTS = ("send ", "invia", "create ", "crea ", "update ", "aggiorna", "upload", "post ", "publish", "scrivi", "modifica")
    def classify(self, prompt, server=None, tool=None):
        p = (prompt or "").lower(); t = (tool or "").lower()
        if any(h in p for h in DESTRUCTIVE_HINTS): return "destructive"
        if any(h in p for h in PRIVILEGED_HINTS): return "privileged"
        if server in self.WRITE_SERVERS or any(x in t for x in ("write","create","update","delete","send","upload","execute","run_")): return "write"
        if server in self.EXTERNAL_SERVERS or t in {"fang_llm","fang_debate","fang_recursive"}: return "external"
        if any(h in p for h in self.WRITE_HINTS): return "write"
        if server in self.READ_SERVERS: return "read"
        return "unknown"

    def get_trust_level(self):
        return (os.environ.get("FANGBRIDGE_TRUST") or "local").strip().lower() or "local"

    def check(self, server=None, tool=None, prompt="", request_id=None, trust_level=None):
        """Decide PRIMA del dispatch.

        Trust boundary: locale (Codewhale TUI) = fidato, perimetro esteso,
        nessun deny (ma audit completo). Remoto (REST/telegram) = restrittivo:
        read auto, write via policy, destructive/privileged deny.
        """
        trust = (trust_level or self.get_trust_level())
        risk = self.classify(prompt, server, tool)
        if trust == "local":
            decision, reason = "allow", f"local trusted ({risk})"
        else:
            default = RISK_CLASSES.get(risk, RISK_CLASSES["unknown"])["default"]
            if default == "allow":
                decision, reason = "allow", f"{risk}: auto"
            elif default == "policy":
                decision, reason = self._apply_policy(server, tool)
            else:
                decision, reason = "deny", f"{risk}: richiede approvazione esplicita"
        rec = audit_event("policy_check", server=server, tool=tool,
                          decision=decision, reason=reason,
                          request_id=request_id, risk_class=risk, trust_level=trust)
        rec["risk_class"] = risk
        rec["trust_level"] = trust
        return rec

    def _apply_policy(self, server, tool):
        if self._policy is None:
            return "deny", "no policy configured (fail-closed)"
        try:
            p = self._policy.check(server or "agent", tool or "tool")
            if p.get("allowed", False):
                return "allow", "policy allow"
            return "deny", p.get("reason", "policy deny")
        except Exception:
            return "deny", "policy error (fail-closed)"

try:
    from fangbridge_policy import policy as _policy_engine
except Exception:
    _policy_engine = None
enforcer = PolicyEnforcer(_policy_engine)

# ─── MCP wrapper (tools: security_check, security_classify) ───
def handle(req):
    m = req.get("method", ""); rid = req.get("id", 0); p = req.get("params", {})
    if m == "tools/list":
        return {"jsonrpc": "2.0", "id": rid, "result": {"tools": [
            {"name": "security_check", "description": "Valuta preventivamente un'operazione (risk class + allow/deny) prima di eseguirla.",
             "inputSchema": {"type": "object", "properties": {"server": {"type": "string"}, "tool": {"type": "string"}, "prompt": {"type": "string"}}}},
            {"name": "security_classify", "description": "Classifica un prompt secondo il risk model (read/write/destructive/privileged/external).",
             "inputSchema": {"type": "object", "properties": {"prompt": {"type": "string"}, "server": {"type": "string"}}}},
        ]}}
    if m == "tools/call":
        t = p.get("name", ""); a = p.get("arguments", {})
        if t == "security_check":
            r = enforcer.check(a.get("server"), a.get("tool"), a.get("prompt", ""))
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False)}]}}
        if t == "security_classify":
            r = {"risk_class": enforcer.classify(a.get("prompt", ""), a.get("server"), a.get("tool"))}
            return {"jsonrpc": "2.0", "id": rid, "result": {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False)}]}}
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Not found"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
