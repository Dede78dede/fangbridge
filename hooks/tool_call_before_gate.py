#!/usr/bin/env python3
"""FangBridge Security Gate — tool_call_before steering hook per CodeWhale.

Blocca o forza l'approvazione dei comandi shell distruttivi PRIMA
dell'esecuzione. La regola P0 ("comandi distruttivi → conferma esplicita")
diventa un gate reale, non un semplice consiglio.

Contratto (docs CodeWhale HOOKS.md, eventi steering):
  - exit 0 + {"decision": "deny", "reason": "..."}  -> chiamata bloccata
  - exit 0 + {"decision": "ask",  "reason": "..."}  -> richiesta approvazione
  - exit 0 + stdout vuoto                          -> permessa (allow implicito)
  - qualunque errore -> exit 0 vuoto (fail-open, mai bloccare l'utente)

DENY (catastrofico, nessuna approvazione basta):
  - mkfs.* (formattazione dischi)
  - dd su /dev/sd*, /dev/mmcblk*, /dev/nvme
  - rm -rf su /, /home, ~ (radice o home)
  - fork bomb :(){ :|:& };:
  - chmod -R 777 su /

MCP (Fase 15): tool MCP distruttivi per nome -> deny/ask; lettura allow. Fail-open dichiarato.

ASK (rischioso ma a volte legittimo):
  - git push --force / --force-with-lease
  - DROP TABLE / DROP DATABASE
  - rm -rf generico (non-radice)
  - shutdown / reboot / systemctl stop|disable
  - kill -9 su PID di sistema
  - curl | bash (piping remoto a shell)
"""
import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from audit_log import audit
except Exception:
    def audit(livello: str, canale: str, tool: str, decisione: str,
              regola: str = "", sessione: str = "") -> None:
        pass

# rm e' gestito da _rm_decision (Fase 34): la vecchia regex deny con \b
# dopo "/" lasciava passare "rm -rf /" e "rm -rf ~" come ask, "rm -fr /"
# come allow, e negava "rm -rf /tmp/build" (falso positivo). Casi eval:
# evals/cases.json gate-rm-*.
DENY_PATTERNS = [
    r"mkfs\.?\w*",
    r"\bdd\b[^\n]*of=/(dev/sd[a-z]|dev/mmcblk|dev/nvme)",
    r":\(\)\s*\{\s*:\|:&\s*\}\s*;?\s*:",
    r"chmod\s+-R\s+777\s+/",
    r">\s*/dev/sd[a-z]",
]

ASK_PATTERNS = [
    # Connessioni local-host (docs/68): azioni rete/device = ask; status/dry-run allow.
    r"fang-connessioni(?!\s+--(status|dry-run))",
    r"\btailscale\s+(up|down)\b",
    r"\badb\s+(shell|connect|tcpip)\b",
    r"\bnmcli\s+(connection|device)\s+(up|down|connect|disconnect|delete)\b",
    r"\bbluetoothctl\s+(connect|pair|power|trust)\b",
    r"git\s+push\s+(-f|--force)",
    r"DROP\s+(TABLE|DATABASE)",
    r"\b(shutdown|reboot|poweroff)\b",
    r"systemctl\s+(stop|disable)",
    r"kill\s+-9\s+[0-9]+",
    r"curl[^\n]*\|\s*(ba)?sh\b",
]

MCP_DENY_NAME = [r"wipe", r"format[_-]?(disk|drive|device)", r"mkfs", r"drop[_-]?(database|table)", r"delete[_-]?all", r"purge[_-]?all", r"factory[_-]?reset"]
MCP_ASK_NAME = [r"lean_(build|run|search)", r"delete", r"remove", r"drop", r"truncate", r"destroy", r"kill", r"shell", r"exec", r"run[_-]?command", r"send", r"install", r"merge", r"write", r"upload", r"backup", r"create", r"transfer", r"payment", r"purchase", r"shutdown", r"reboot",
                # Connessioni local-host: rete/device = ask (docs/68)
                r"tailscale", r"shizuku", r"tethering", r"connessioni",
                r"adb[_-]?(shell|connect|start)",
                r"bluetooth[_-]?(connect|pair|power)",
                r"kdeconnect[_-]?(connect|refresh)"]
PROTECTED_POLICY_PATHS = [
    "src/fangbridge/lazy_executor.py",
    "src/fangbridge/lazy_integration.py",
    "src/fangbridge/discoverability.py",
    "src/fangbridge/ram_manager.py",
    "config/tool-catalog.json", "config/component-state.json",
    "config/sandbox-profiles.json", "config/budget-policy.toml",
    "hooks/tool_call_before_gate.py", "instructions/fangbridge-core.md",
]


def _protected_policy_hit(payload_text: str) -> str | None:
    """Fase139: admission non e' boundary se agente puo editare policy."""
    low = payload_text.replace("\\", "/")
    for rel in PROTECTED_POLICY_PATHS:
        if rel in low:
            return rel
    return None


MCP_READ_NAME = [r"search", r"read", r"list", r"get", r"status", r"health", r"show", r"recall", r"fetch", r"query",
                 # Fase32 matematica: calcolo read-only, nessun tool distruttivo
                 r"kaprekar", r"sympy", r"symbolic", r"z3_", r"epistemic", r"verify",
                 # Fase39 Lean read-only; build/run/search sono ask sopra
                 r"lean_(status|diagnostics|goals|hover)"]


def _deny_reason(cmd: str, patterns: list[str]) -> str | None:
    for p in patterns:
        if re.search(p, cmd):
            return p
    return None


_RM_ROOT_TARGETS = {"/", "/*", "~", "~/", "~/*", "$HOME", "${HOME}",
                    "$HOME/", "/home", "/root"}


def _rm_decision(cmd: str) -> str | None:
    """Decisione per invocazioni rm: 'deny'|'ask'|None (Fase 34).

    deny: rm ricorsivo su radice/home (/ / /* ~ $HOME /home[/...] /root[/...]),
    con qualunque forma di flag (-rf, -fr, -r -f, --recursive --force).
    ask: rm ricorsivo+force su altri target. Altrimenti None.
    """
    decision: str | None = None
    for segment in re.split(r";|&&|\|\||\|", cmd):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            tokens = segment.split()
        for i, tok in enumerate(tokens):
            if os.path.basename(tok) != "rm":
                continue
            recursive, force, targets = _parse_rm_args(tokens[i + 1:])
            if not recursive:
                continue
            if any(t in _RM_ROOT_TARGETS or t.startswith(("/home/", "/root/"))
                   for t in targets):
                return "deny"
            if force and targets:
                decision = "ask"
    return decision


def _parse_rm_args(args: list[str]) -> tuple[bool, bool, list[str]]:
    recursive = force = False
    targets: list[str] = []
    for arg in args:
        if arg == "--":
            continue
        if arg == "--recursive":
            recursive = True
        elif arg == "--force":
            force = True
        elif arg.startswith("-") and len(arg) > 1 and not targets:
            recursive = recursive or "r" in arg or "R" in arg
            force = force or "f" in arg
        else:
            targets.append(arg)
    return recursive, force, targets


def main() -> None:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        sys.exit(0)

    # Payload: nome tool + input (campi difensivi)
    tool = (payload or {}).get("tool_name") or (payload or {}).get("tool") or ""
    inp = ((payload or {}).get("tool_input")
           or (payload or {}).get("input")
           or (payload or {}).get("arguments") or {})
    cmd = ""
    if isinstance(inp, dict):
        cmd = str(inp.get("command") or inp.get("cmd") or "")
    elif isinstance(inp, str):
        cmd = inp

    session = str((payload or {}).get("session_id") or "")
    tool_l = str(tool).lower()
    # File/edit/apply_patch/shell che toccano policy/allowlist: ask operator.
    # Letture pure restano allow; write/edit/shell con path protetto no.
    payload_text = json.dumps(inp, ensure_ascii=False) if inp else ""
    protected = _protected_policy_hit(payload_text)
    write_like = any(k in tool_l for k in (
        "write", "edit", "patch", "apply", "shell", "bash", "exec"))
    if protected and write_like:
        audit("L1", "locale", tool, "ask", "protected-policy:"+protected, session)
        print(json.dumps({"decision": "ask", "reason":
            "Modifica path policy/allowlist protetto (%s): diff e gate "
            "operator richiesti, admission non e boundary da sola." % protected}))
        sys.exit(0)
    is_shell = tool in ("exec_shell", "task_shell_start", "bash")
    is_mcp = tool_l.startswith("mcp_") or "mcp" in tool_l
    if not is_shell and not is_mcp:
        sys.exit(0)
    if is_mcp and not is_shell:
        hit = _deny_reason(tool_l, MCP_DENY_NAME)
        if hit:
            audit("L1", "locale", tool, "deny", "mcp:"+hit, session)
            print(json.dumps({"decision": "deny", "reason": "Tool MCP distruttivo bloccato dal FangBridge Security Gate (pattern: %s)." % hit}))
            sys.exit(0)
        if _deny_reason(tool_l, MCP_READ_NAME) and not _deny_reason(tool_l, MCP_ASK_NAME):
            sys.exit(0)
        hit = _deny_reason(tool_l, MCP_ASK_NAME)
        if hit:
            audit("L1", "locale", tool, "ask", "mcp:"+hit, session)
            print(json.dumps({"decision": "ask", "reason": "Tool MCP potenzialmente distruttivo/esterno (pattern: %s): conferma esplicita richiesta." % hit}))
            sys.exit(0)
        if not cmd:
            sys.exit(0)
    if not cmd:
        sys.exit(0)

    # DENY prima (vincola su ASK)
    if _rm_decision(cmd) == "deny":
        audit("L1", "locale", tool, "deny", "rm-recursive-root", session)
        print(json.dumps({
            "decision": "deny",
            "reason": ("rm ricorsivo su radice/home bloccato dal FangBridge "
                       "Security Gate. Se l'operazione è davvero voluta, "
                       "eseguirla manualmente nel terminale.")
        }))
        sys.exit(0)
    hit = _deny_reason(cmd, DENY_PATTERNS)
    if hit:
        audit("L1", "locale", tool, "deny", hit, session)
        print(json.dumps({
            "decision": "deny",
            "reason": ("Comando distruttivo bloccato dal FangBridge Security Gate "
                       "(pattern: %s). Se l'operazione è davvero voluta, eseguirla "
                       "manualmente nel terminale." % hit)
        }))
        sys.exit(0)

    if _rm_decision(cmd) == "ask":
        audit("L1", "locale", tool, "ask", "rm-recursive-force", session)
        print(json.dumps({
            "decision": "ask",
            "reason": ("rm ricorsivo forzato: conferma esplicita richiesta "
                       "dal FangBridge Security Gate.")
        }))
        sys.exit(0)
    hit = _deny_reason(cmd, ASK_PATTERNS)
    if hit:
        audit("L1", "locale", tool, "ask", hit, session)
        print(json.dumps({
            "decision": "ask",
            "reason": ("Comando potenzialmente distruttivo (pattern: %s): "
                       "conferma esplicita richiesta." % hit)
        }))
        sys.exit(0)

    sys.exit(0)  # allow


if __name__ == "__main__":
    main()
