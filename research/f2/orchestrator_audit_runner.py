#!/usr/bin/env python3
"""F2-10: audit contrattuale dei 20 moduli orchestratori (import + tools/list + schema).

Per ogni modulo in ORCH_MODULES: exists, import-safe, handle presente, tools/list
risponde con envelope JSON-RPC corretto, ogni tool ha inputSchema.
Non esegue tools/call (evita side effect).
"""
import json, os, sys, time, glob, importlib, threading

sys.path.insert(0, "/home/utente/.deepseek/mcp-servers")
sys.path.insert(0, "/home/utente/.deepseek/src")

# carica ORCH_MODULES dal meta-router
mr = importlib.import_module("fangbridge_meta_router")
ORCH = getattr(mr, "ORCH_MODULES", {})

NOW = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
report = {"generated_at": NOW, "modules": {}}

def probe(mod_name):
    r = {"import": False, "handle": False, "tools_list": False, "tools": 0,
         "missing_inputSchema": [], "error": None}
    try:
        m = importlib.import_module(mod_name)
        r["import"] = True
        if not hasattr(m, "handle"):
            r["error"] = "no handle()"
            return r
        r["handle"] = True
        resp = m.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
        if not isinstance(resp, dict) or "result" not in resp:
            r["error"] = "tools/list envelope non valido"
            return r
        tools = resp["result"].get("tools", [])
        r["tools_list"] = True
        r["tools"] = len(tools)
        for t in tools:
            if not t.get("inputSchema"):
                r["missing_inputSchema"].append(t.get("name", "?"))
    except Exception as e:
        r["error"] = str(e)[:160]
    return r

for alias, mod in sorted(ORCH.items()):
    report["modules"][alias] = {"python_module": mod, **probe(mod)}

ok = sum(1 for v in report["modules"].values() if v["import"] and v["tools_list"])
report["summary"] = {
    "total": len(ORCH),
    "import_and_tools_list_ok": ok,
    "failed": len(ORCH) - ok,
}

out = os.path.join(glob.glob("/home/utente/workspace/*bridge")[0], "research", "f2", "orchestrator_audit.json")
json.dump(report, open(out, "w"), ensure_ascii=False, indent=2)

print(f"audit: {ok}/{len(ORCH)} moduli con import+tools/list OK")
for alias, v in sorted(report["modules"].items()):
    flag = "OK" if (v["import"] and v["tools_list"]) else "FAIL"
    err = v["error"] or (", ".join(v["missing_inputSchema"]) if v["missing_inputSchema"] else "")
    print(f"  {flag} {alias}: {v['tools']} tool {('(' + err + ')') if err else ''}")
print("output:", out)
