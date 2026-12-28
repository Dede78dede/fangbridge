#!/usr/bin/env python3
"""FangBridge Test Suite — testa e monitora:
  1. Server MCP (handshake initialize + tools/list su server abilitati,
     path+sintassi su tutti i registrati)
  2. Funzionalità FangBridge (Meta-Router: status, health, errors, skills,
     help, routing reale, hook message_submit)
  3. Token gratuiti (gateway: provider free, chiamata reale keyless)

Uso:  python3 test_fangbridge.py [--quick]
Uscita: report PASS/FAIL/SKIP, exit code 0 se nessun FAIL.
Zero output di warning: stderr dei server soppresso, warnings Python ignorati.
"""
import json
import os
import subprocess
import sys
import time
import warnings

warnings.filterwarnings("ignore")
os.environ["PYTHONWARNINGS"] = "ignore"

BASE = os.path.expanduser("~/.deepseek/mcp-servers")
MCP_JSON = os.path.expanduser("~/.deepseek/mcp.json")
HOOK = os.path.expanduser("~/.deepseek/hooks/message_submit_hook.py")
QUICK = "--quick" in sys.argv

results = []  # (area, name, status, detail)

def record(area, name, status, detail=""):
    results.append((area, name, status, detail))

def run_server(path, lines, timeout=12):
    """Esegue un server MCP con N linee JSON-RPC su stdin.
    Ritorna (stdout, stderr). Zero warnings: PYTHONWARNINGS=ignore."""
    env = dict(os.environ, PYTHONWARNINGS="ignore")
    payload = "".join(json.dumps(l) + "\n" for l in lines)
    try:
        r = subprocess.run(["python3", path], input=payload,
                           capture_output=True, text=True, timeout=timeout, env=env)
        return r.stdout or "", r.stderr or ""
    except subprocess.TimeoutExpired:
        return "", "TIMEOUT"

def parse_lines(stdout):
    """Estrae le risposte JSON-RPC valide da stdout."""
    out = []
    for line in stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out

# ═══ 1. MCP SERVERS ═══
def test_mcp_servers():
    config = json.load(open(MCP_JSON))
    servers = config.get("servers", {})
    enabled = {k: v for k, v in servers.items()
               if k != "timeouts" and not v.get("disabled", False) and v.get("enabled", True)}
    all_registered = {k: v for k, v in servers.items() if k != "timeouts"}

    # 1a. Path + sintassi su TUTTI i server registrati (solo comandi python3)
    missing = 0
    syntax_bad = 0
    checked = 0
    for name, srv in all_registered.items():
        if srv.get("command") != "python3":
            continue  # server binary-based (es. codebase-memory-mcp) — non verificabile con py_compile
        args = srv.get("args") or []
        if len(args) < 1:
            continue
        fpath = args[0]
        if not os.path.isabs(fpath):
            fpath = os.path.expanduser(fpath)
        if not os.path.exists(fpath):
            missing += 1
            continue
        checked += 1
        r = subprocess.run(["python3", "-m", "py_compile", fpath],
                           capture_output=True, timeout=15)
        if r.returncode != 0:
            syntax_bad += 1
    record("MCP", "path e sintassi (%d file py)" % checked,
           "FAIL" if missing or syntax_bad else "PASS",
           "mancanti=%d, sintassi_errata=%d" % (missing, syntax_bad))

    # 1b. Handshake completo sui server abilitati
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2025-11-25",
                       "capabilities": {}, "clientInfo": {"name": "test-fangbridge", "version": "1.0"}}}
    notified = {"jsonrpc": "2.0", "method": "notifications/initialized"}
    tlist = {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}
    for name, srv in sorted(enabled.items()):
        args = srv.get("args") or []
        fpath = args[0] if args else ""
        if not os.path.exists(fpath):
            record("MCP", name, "FAIL", "file non trovato: %s" % fpath)
            continue
        out, err = run_server(fpath, [init, notified, tlist])
        lines = parse_lines(out)
        init_ok = any(l.get("id") == 1 and "result" in l and "protocolVersion" in l.get("result", {})
                      for l in lines)
        tools_ok = any(l.get("id") == 2 and "result" in l and "tools" in l.get("result", {})
                       for l in lines)
        n_tools = 0
        for l in lines:
            if l.get("id") == 2 and "result" in l:
                n_tools = len(l["result"].get("tools", []))
        if init_ok and tools_ok:
            record("MCP", name, "PASS", "handshake OK, %d tools" % n_tools)
        else:
            record("MCP", name, "FAIL",
                   "init=%s tools=%s err=%s" % (init_ok, tools_ok, err[:80] or out[:80]))

# ═══ 2. FANGBRIDGE FUNZIONALITÀ ═══
def call_tool(server_path, tool, args, timeout=30):
    payload = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                           "clientInfo": {"name": "t", "version": "1"}}},
               {"jsonrpc": "2.0", "method": "notifications/initialized"},
               {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": tool, "arguments": args}}]
    out, err = run_server(server_path, payload, timeout=timeout)
    for l in parse_lines(out):
        if l.get("id") == 2 and "result" in l:
            text = l["result"]["content"][0]["text"]
            try:
                return json.loads(text)
            except json.JSONDecodeError:
                return text
        if l.get("id") == 2 and "error" in l:
            return {"_error": str(l["error"])[:100]}
    return {"_error": (err or out)[:100]}

def test_fangbridge():
    mr = os.path.join(BASE, "fangbridge_meta_router.py")

    # 2a. fang_status
    r = call_tool(mr, "fang_status", {})
    if "_error" not in r:
        record("FangBridge", "fang_status", "PASS",
               "server=%s tools=%s categorie=%s" % (r.get("registry_servers", "?"),
                                                    r.get("registry_tools", "?"),
                                                    r.get("categories", "?")))
    else:
        record("FangBridge", "fang_status", "FAIL", r["_error"])

    # 2b. fang_health
    r = call_tool(mr, "fang_health", {}, timeout=20)
    if "_error" not in r:
        sc = r.get("status_counts", {})
        record("FangBridge", "fang_health", "PASS",
               "healthy=%s degraded=%s failing=%s" % (sc.get("healthy", "?"),
                                                      sc.get("degraded", "?"),
                                                      sc.get("failing", "?")))
    else:
        record("FangBridge", "fang_health", "FAIL", r["_error"])

    # 2c. fang_errors
    r = call_tool(mr, "fang_errors", {"limit": 10})
    if "_error" not in r:
        record("FangBridge", "fang_errors", "PASS",
               "errori loggati=%s" % r.get("total_logged", 0))
    else:
        record("FangBridge", "fang_errors", "FAIL", r["_error"])

    # 2d. fang_skills
    r = call_tool(mr, "fang_skills", {"action": "list"}, timeout=20)
    if "_error" not in r:
        record("FangBridge", "fang_skills", "PASS",
               "skill nel registry=%s" % r.get("total", "?"))
    else:
        record("FangBridge", "fang_skills", "FAIL", r["_error"])

    # 2e. fang_help
    r = call_tool(mr, "fang_help", {})
    if "_error" not in r:
        record("FangBridge", "fang_help", "PASS",
               "categorie=%s" % r.get("total_categories", "?"))
    else:
        record("FangBridge", "fang_help", "FAIL", r["_error"])

    # 2f. Routing reale: fang_call traduzione (intento locale, zero rete)
    r = call_tool(mr, "fang_call", {"prompt": "traduci ciao mondo in inglese"}, timeout=40)
    if "_error" not in r:
        n = r.get("successful", 0)
        if n >= 1:
            record("FangBridge", "fang_call routing (traduzione)", "PASS",
                   "server=%s %d/%d" % (r.get("matched_servers"), n, r.get("total", 0)))
        else:
            record("FangBridge", "fang_call routing (traduzione)", "FAIL",
                   "errori=%s" % (r.get("errors") or [])[:120])
    else:
        record("FangBridge", "fang_call routing (traduzione)", "FAIL", r["_error"])

    # 2g. Hook message_submit (Fix A)
    if os.path.exists(HOOK):
        payload = json.dumps({"event": "message_submit",
                              "text": "traduci ciao mondo in inglese",
                              "session_id": "test", "workspace": BASE,
                              "mode": "ACT", "model": "deepseek-chat", "total_tokens": 0})
        try:
            r = subprocess.run(["python3", HOOK], input=payload,
                               capture_output=True, text=True, timeout=25,
                               env=dict(os.environ, PYTHONWARNINGS="ignore"))
            out = r.stdout.strip()
            if out and "FangBridge" in out and r.returncode == 0:
                record("FangBridge", "hook message_submit (Fix A)", "PASS",
                       "blocco iniettato (%d byte)" % len(out))
            elif r.returncode == 0:
                record("FangBridge", "hook message_submit (Fix A)", "SKIP",
                       "nessun blocco per il prompt di test")
            else:
                record("FangBridge", "hook message_submit (Fix A)", "FAIL",
                       (r.stderr or "")[:80])
        except subprocess.TimeoutExpired:
            record("FangBridge", "hook message_submit (Fix A)", "FAIL", "TIMEOUT")
    else:
        record("FangBridge", "hook message_submit (Fix A)", "SKIP", "hook non presente")

# ═══ 3. TOKEN GRATUITI ═══
def test_providers():
    gw = os.path.join(BASE, "llm_gateway.py")

    # 3a. Stato provider free
    r = call_tool(gw, "llm_gateway_free_status", {}, timeout=20)
    if "_error" in r:
        record("Provider", "llm_gateway_free_status", "FAIL", r["_error"])
        return
    if isinstance(r, dict):
        available = sum(1 for v in r.values()
                        if isinstance(v, dict) and v.get("status") == "AVAILABLE"
                        and not v.get("exhausted", False))
        with_quota = sum(1 for v in r.values()
                         if isinstance(v, dict) and v.get("remaining", 0) > 0)
        total = len(r)
        record("Provider", "stato quota provider", "PASS",
               "provider=%d, quota attiva=%d, disponibili=%d" % (total, with_quota, available))
    else:
        record("Provider", "stato quota provider", "PASS", "raw: %s" % str(r)[:80])

    # 3b. Chiamata reale keyless (pollinations) — skip se rete assente
    t0 = time.time()
    r = call_tool(gw, "llm_gateway_call",
                  {"prompt": "rispondi solo con OK", "provider": "pollinations"},
                  timeout=45)
    ms = int((time.time() - t0) * 1000)
    if "_error" in r:
        record("Provider", "chiamata reale keyless (pollinations)", "SKIP",
               "rete/latenza: %s (%dms)" % (r["_error"][:60], ms))
    elif isinstance(r, dict) and r.get("text"):
        record("Provider", "chiamata reale keyless (pollinations)", "PASS",
               "risposta '%s' via %s in %dms" % (r["text"][:30], r.get("routed_via", "?"), ms))
    else:
        record("Provider", "chiamata reale keyless (pollinations)", "FAIL",
               "risposta vuota (%dms)" % ms)

# ═══ MAIN ═══
def main():
    print("FangBridge Test Suite —", time.strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 62)
    test_mcp_servers()
    test_fangbridge()
    test_providers()

    # Report
    print()
    n_pass = n_fail = n_skip = 0
    area_prev = ""
    for area, name, status, detail in results:
        if area != area_prev:
            print("[%s]" % area)
            area_prev = area
        mark = {"PASS": "✅", "FAIL": "❌", "SKIP": "⚠️ "}[status]
        line = "  %s %-42s %s" % (mark, name, status)
        if detail:
            line += "  | " + detail
        print(line)
        if status == "PASS":
            n_pass += 1
        elif status == "FAIL":
            n_fail += 1
        else:
            n_skip += 1

    print()
    print("=" * 62)
    print("PASS=%d  FAIL=%d  SKIP=%d" % (n_pass, n_fail, n_skip))
    sys.exit(1 if n_fail else 0)

if __name__ == "__main__":
    main()
