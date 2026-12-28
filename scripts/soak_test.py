#!/usr/bin/env python3
"""Bounded soak runner. Default: 60s synthetic local check.

Real MCP soak is explicit (--mcp) with duration/interval/iteration caps;
the old script ran 1h of LLM calls by default with unbounded capture,
substring success and percentile index overflow.
"""
from __future__ import annotations
import argparse, csv, json, os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "mcp-servers"))
from fangbridge.soak import run_soak

def mcp_call(iteration: int) -> dict:
    from fangbridge_proc import run_bounded
    payload = "\n".join(json.dumps(x) for x in (
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2024-11-05", "capabilities": {},
            "clientInfo": {"name": "fang-soak", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
         "params": {"name": "sequential_run",
                    "arguments": {"query": f"soak {iteration}: summarize AI in 1 sentence"}}},
    )) + "\n"
    r = run_bounded([sys.executable, str(ROOT / "mcp-servers/fangbridge_sequential.py")],
                    timeout=120, input_text=payload, output_cap=262_144)
    if r["timed_out"]:
        return {"success": False, "error": "timeout_outcome_unknown"}
    for line in r["stdout"].splitlines():
        try:
            resp = json.loads(line)
        except ValueError:
            continue
        if resp.get("id") == 2:
            return {"success": "result" in resp,
                    "error": "" if "result" in resp else "mcp_error"}
    return {"success": False, "error": "no_response"}

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--duration-s", type=float, default=60.0)
    ap.add_argument("--interval-s", type=float, default=60.0)
    ap.add_argument("--max-iterations", type=int, default=100)
    ap.add_argument("--mcp", action="store_true",
                    help="real sequential MCP soak (explicit, may use free providers)")
    ap.add_argument("--out-dir", default=str(ROOT / "reports"))
    args = ap.parse_args()
    call = mcp_call if args.mcp else (lambda i: {"success": True})
    result = run_soak(call, duration_s=args.duration_s,
                      interval_s=args.interval_s,
                      max_iterations=args.max_iterations)
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    with open(out / "soak_test.csv", "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["iteration", "latency_ms", "success", "error"])
        writer.writeheader(); writer.writerows(result["results"])
    summary = {k: v for k, v in result.items() if k != "results"}
    (out / "soak_test.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return 0 if result["failures"] == 0 else 1

if __name__ == "__main__":
    raise SystemExit(main())
