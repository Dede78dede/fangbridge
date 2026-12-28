#!/usr/bin/env python3
"""FangBridge Preflight — controllo rapido pre-sessione (~10s).
Verifica: config TOML, formato hook, provider fangbridge, mcp.json sano,
servizi attivi, registry completo, provider free, risorse sistema.

Uso:  python3 preflight_fangbridge.py
Uscita: report PASS/FAIL/WARN, exit 1 se c'è un FAIL bloccante.
È il fratello veloce di test_fangbridge.py (che fa il check completo).
"""
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request

import tomllib

results = []

def check(name, ok, detail="", warn=False):
    results.append((name, ok, detail, warn))

# ═══ 1. CONFIG ═══
def check_config():
    for path in ["~/.codewhale/config.toml", "~/.codewhale/settings.toml"]:
        p = os.path.expanduser(path)
        try:
            with open(p, "rb") as f:
                tomllib.load(f)
            check("TOML " + os.path.basename(p), True)
        except Exception as e:
            check("TOML " + os.path.basename(p), False, str(e)[:80])

    # Formato hook: deve usare [[hooks.hooks]], non il legacy pre_turn
    cfg_path = os.path.expanduser("~/.codewhale/config.toml")
    raw = open(cfg_path).read()
    if "[[hooks.hooks]]" in raw and "event = \"message_submit\"" in raw:
        check("hook message_submit (Fix A)", True)
    elif "pre_turn" in raw and "[[hooks.hooks]]" not in raw:
        check("hook message_submit (Fix A)", False, "formato legacy pre_turn — hook non scatta")
    else:
        check("hook message_submit (Fix A)", False, "sezione hook assente")

    # Provider fangbridge
    if "[providers.fangbridge]" in raw and "openai-compatible" in raw:
        check("provider fangbridge configurato", True)
    else:
        check("provider fangbridge configurato", False, "manca [providers.fangbridge]")

# ═══ 2. MCP.JSON ═══
def check_mcp_json():
    p = os.path.expanduser("~/.deepseek/mcp.json")
    try:
        d = json.load(open(p))
    except Exception as e:
        check("mcp.json valido", False, str(e)[:80])
        return
    dup = 0
    for name, srv in d.get("servers", {}).items():
        if name == "timeouts":
            continue
        args = srv.get("args") or []
        if args and args[0] == srv.get("command"):
            dup += 1
    check("mcp.json sano (niente doppio python3)", dup == 0,
          "%d entry con comando duplicato" % dup if dup else "")

# ═══ 3. REGISTRY ═══
def check_registry():
    p = os.path.expanduser("~/.deepseek/data/meta_registry.json")
    try:
        d = json.load(open(p))
        missing = [s for s in ("llm-gateway", "fangbridge-meta-router") if s not in d]
        check("registry completo (gateway + meta-router)", not missing,
              "mancanti: " + ",".join(missing) if missing else "%d server" % len(d))
    except Exception as e:
        check("registry completo", False, str(e)[:80])

# ═══ 4. SERVIZI ═══
SERVICES = [
    ("API FangBridge2API", 4201, False),
    ("Ollama (embedding RAG)", 11434, False),
    ("Syncthing", 8384, True),
    ("Ngrok", 4040, True),
]

def check_services():
    for name, port, optional in SERVICES:
        try:
            urllib.request.urlopen("http://localhost:%d" % port, timeout=2)
            check("servizio %s" % name, True, ":%d" % port)
        except Exception:
            check("servizio %s" % name, False, "porta %d giù" % port, warn=optional)

# ═══ 5. PROVIDER FREE ═══
def check_providers():
    gw = os.path.expanduser("~/.deepseek/mcp-servers/llm_gateway.py")
    lines = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                    "clientInfo": {"name": "preflight", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "llm_gateway_free_status", "arguments": {}}},
    ]
    payload = "".join(json.dumps(l) + "\n" for l in lines)
    try:
        r = subprocess.run(["python3", gw], input=payload, capture_output=True,
                           text=True, timeout=20)
        for line in (r.stdout or "").splitlines():
            try:
                resp = json.loads(line)
                if resp.get("id") == 2 and "result" in resp:
                    data = json.loads(resp["result"]["content"][0]["text"])
                    avail = sum(1 for v in data.values()
                                if isinstance(v, dict) and v.get("status") == "AVAILABLE")
                    check("provider free disponibili", avail > 0,
                          "%d disponibili su %d" % (avail, len(data)))
                    return
            except json.JSONDecodeError:
                pass
        check("provider free disponibili", False, "nessuna risposta gateway")
    except Exception as e:
        check("provider free disponibili", False, str(e)[:80])

# ═══ 6. RISORSE ═══
def check_resources():
    free_mb = int(subprocess.run(["free", "-m"], capture_output=True, text=True).stdout
                  .splitlines()[1].split()[-1])
    total, used, free_gb = shutil.disk_usage("/")
    check("RAM disponibile", free_mb > 200, "%d MB" % free_mb,
          warn=(free_mb <= 400))
    check("disco libero", free_gb > 5 * 1024**3, "%d GB" % (free_gb // 1024**3),
          warn=(free_gb <= 10 * 1024**3))

# ═══ MAIN ═══
def main():
    print("FangBridge Preflight —", time.strftime("%H:%M:%S"))
    print("=" * 58)
    check_config()
    check_mcp_json()
    check_registry()
    check_services()
    check_providers()
    check_resources()

    print()
    fails = warns = 0
    for name, ok, detail, warn in results:
        if ok:
            mark = "✅"
        elif warn:
            mark = "⚠️ "
            warns += 1
        else:
            mark = "❌"
            fails += 1
        line = "  %s %-38s" % (mark, name)
        if detail:
            line += " | " + detail
        print(line)

    print()
    print("=" * 58)
    print("FAIL=%d  WARN=%d  PASS=%d" % (fails, warns, len(results) - fails - warns))
    if fails:
        print("→ correggere i FAIL prima di iniziare una sessione lunga")
    sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
