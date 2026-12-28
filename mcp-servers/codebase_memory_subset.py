#!/usr/bin/env python3
"""Fase178 P1: proxy stdio codebase-memory subset 4 tool (shadow).

Filtra tools/list a search_graph/search_code/get_architecture/trace_path
e rifiuta tools/call fuori subset. Rollback: profilo core-lite diretto.
Schema misurato scripts/fang-schema-audit. Mai default senza A/B+gate.
"""
import json, subprocess, sys, threading
ALLOWED = {"search_graph", "search_code", "get_architecture", "trace_path"}
def main():
    proc = subprocess.Popen(["codebase-memory-mcp", "serve"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    def pump_in():
        for line in sys.stdin:
            try:
                d = json.loads(line)
                if d.get("method") == "tools/call" and \
                        d.get("params", {}).get("name") not in ALLOWED:
                    print(json.dumps({"jsonrpc": "2.0", "id": d.get("id"),
                        "error": {"code": -32601, "message":
                        "tool fuori subset P1; profilo coding-full opt-in"}}),
                        flush=True)
                    continue
            except Exception:
                pass
            proc.stdin.write(line); proc.stdin.flush()
        proc.stdin.close()
    threading.Thread(target=pump_in, daemon=True).start()
    for line in proc.stdout:
        try:
            d = json.loads(line)
            tools = d.get("result", {}).get("tools")
            if isinstance(tools, list):
                d["result"]["tools"] = [t for t in tools
                                        if t.get("name") in ALLOWED]
                line = json.dumps(d) + "\n"
        except Exception:
            pass
        sys.stdout.write(line); sys.stdout.flush()
if __name__ == "__main__":
    main()
