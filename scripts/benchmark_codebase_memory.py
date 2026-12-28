#!/usr/bin/env python3
"""Benchmark read-only codebase-memory (Fase 38, roadmap report 51).

Misura 14 task fissi via MCP stdio persistente su un progetto gia'
indicizzato: byte di risposta (proxy token = byte/4, dichiarato),
latenza per chiamata, hit/miss contro ground truth nota del repo
FangBridge a Fase 37. Nessun tool di scrittura: solo search/query/
snippet/trace/architecture/schema. L'indicizzazione resta fuori:
va fatta prima, esplicitamente, con mode fast e persistence false.

Uso:
  codebase-memory-mcp cli index_repository --repo-path <export> \
      --name fangbridge-fase38 --mode fast --persistence false
  python3 scripts/benchmark_codebase_memory.py --project fangbridge-fase38

Confronto Serena: stesso export, stessi task tradotti in
find_symbol/find_referencing_symbols/get_symbols_overview, interfaccia
tools (mai REPL), read_only, dashboard/reporting/memoria/shell off.
Vedi docs/58-fase38-serena-benchmark.md.
"""
import argparse
import json
import os
import subprocess
import time

# (nome, tool, argomenti senza project, sottostringa attesa o None=vuoto pulito)
TASKS = [
    ("01-def-build_record", "search_graph",
     {"name_pattern": "build_record", "limit": 5}, "fang_log"),
    ("02-nl-redaction", "search_graph",
     {"query": "sanitize log record secret redaction", "limit": 5}, "sanitize"),
    ("03-snippet-build_record", "get_code_snippet",
     {"qualified_name": "build_record"}, "def build_record"),
    ("04-callers-emit", "trace_path",
     {"function_name": "emit", "direction": "inbound", "depth": 2}, "emit"),
    ("05-callees-log_event", "trace_path",
     {"function_name": "log_event", "direction": "outbound", "depth": 2}, "log_event"),
    ("06-files-fang_log", "search_code",
     {"pattern": "fang_log", "mode": "files", "limit": 20}, "logging.py"),
    ("07-shell-true", "search_code",
     {"pattern": "shell=True", "mode": "compact", "limit": 10,
      "path_filter": "mcp-servers"}, "total_grep_matches"),
    ("08-architecture", "get_architecture",
     {"aspects": ["overview"]}, "fangbridge"),
    ("09-class-Logger", "search_graph",
     {"label": "Class", "name_pattern": "Logger", "limit": 5}, "Logger"),
    ("10-schema", "get_graph_schema", {}, "Function"),
    ("11-query-count-fn", "query_graph",
     {"query": "MATCH (f:Function) RETURN count(f) AS n", "max_rows": 5}, "n"),
    ("12-nonexistent", "search_graph",
     {"name_pattern": "nonexistent_xyz_38", "limit": 5}, None),
    ("13-tests-observer", "search_code",
     {"pattern": "def test_.*observer", "regex": True, "mode": "compact",
      "limit": 10, "path_filter": "tests"}, None),
    ("14-snippet-Logger-neighbors", "get_code_snippet",
     {"qualified_name": "Logger", "include_neighbors": True}, "Logger"),
]

READ_ONLY_TOOLS = {tool for _, tool, _, _ in TASKS}


def run(project: str, binary: str) -> int:
    env = dict(os.environ,
               PATH=os.path.expanduser("~/.local/bin") + ":/usr/bin:/bin")
    proc = subprocess.Popen([binary, "serve"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, env=env)
    counter = [0]

    def rpc(method, params=None, notify=False):
        counter[0] += 1
        msg = {"jsonrpc": "2.0", "method": method}
        if not notify:
            msg["id"] = counter[0]
        if params is not None:
            msg["params"] = params
        start = time.perf_counter()
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()
        if notify:
            return "", 0, 0.0
        resp = proc.stdout.readline()
        return resp, len(resp.encode()), time.perf_counter() - start

    resp, nbytes, secs = rpc("initialize", {
        "protocolVersion": "2024-11-05", "capabilities": {},
        "clientInfo": {"name": "fase38-bench", "version": "1"}})
    print(f"INIT bytes={nbytes} sec={secs:.3f} ok={'result' in resp}")
    rpc("notifications/initialized", {}, notify=True)
    resp, nbytes, secs = rpc("tools/list", {})
    tools = json.loads(resp)["result"]["tools"]
    print(f"TOOLS_LIST n={len(tools)} bytes={nbytes} "
          f"est_tokens={nbytes // 4} sec={secs:.3f}")
    print("TOOLS", ",".join(t["name"] for t in tools))

    total_bytes = 0
    total_secs = 0.0
    ok_count = 0
    for name, tool, args, expect in TASKS:
        resp, nbytes, secs = rpc("tools/call", {
            "name": tool, "arguments": dict(args, project=project)})
        total_bytes += nbytes
        total_secs += secs
        try:
            parsed = json.loads(resp)
            is_error = bool(parsed.get("result", {}).get("isError")) \
                or "error" in parsed
            text = json.dumps(parsed.get("result", parsed))
        except Exception as exc:  # risposta non JSON: errore contato
            is_error, text = True, f"parse-error {exc}"
        if expect is None:
            ok = not is_error
            note = "empty-ok" if ok else "error"
        else:
            ok = (not is_error) and expect.lower() in text.lower()
            note = "hit" if ok else ("isError" if is_error else "MISS")
        ok_count += ok
        print(f"TASK {name} tool={tool} bytes={nbytes} "
              f"est_tokens={nbytes // 4} sec={secs:.3f} ok={int(ok)} {note}")
    print(f"TOTAL tasks={len(TASKS)} ok={ok_count} bytes={total_bytes} "
          f"est_tokens={total_bytes // 4} sec={total_secs:.3f}")
    try:
        with open(f"/proc/{proc.pid}/status") as status:
            rss = [line for line in status
                   if line.startswith("VmRSS")][0].split()[1]
        print(f"SERVER_RSS_KB {rss}")
    except Exception as exc:
        print("SERVER_RSS_KB ?", exc)
    proc.stdin.close()
    try:
        proc.wait(timeout=10)
    except Exception:
        proc.kill()
    print("EXIT", proc.returncode)
    return 0 if ok_count == len(TASKS) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default="fangbridge-fase38")
    parser.add_argument("--binary", default="codebase-memory-mcp")
    args = parser.parse_args()
    return run(args.project, args.binary)


if __name__ == "__main__":
    raise SystemExit(main())
