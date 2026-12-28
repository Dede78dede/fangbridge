#!/usr/bin/env python3
"""FangBridge Final Sprint Runner — esegue tutti i gate in sequenza.
Uso: python3 scripts/sprint_finale.py [--skip-soak] [--skip-benchmark]
"""
import json
import os
import subprocess
import sys
import time

DEEPSEEK = os.path.expanduser("~/.deepseek")
SCRIPTS = f"{DEEPSEEK}/scripts"
REPORTS = f"{DEEPSEEK}/reports"
os.makedirs(REPORTS, exist_ok=True)

RESULTS = {}
START_TIME = time.time()

def run_step(name: str, command: str, timeout: int = 600) -> dict:
    """Run a step, return status."""
    print(f"\n{'='*60}")
    print(f"▶ {name}")
    print(f"{'='*60}")
    t0 = time.time()
    try:
        r = subprocess.run(
            command, shell=True, capture_output=True, text=True,
            timeout=timeout, cwd=DEEPSEEK
        )
        dt = time.time() - t0
        ok = r.returncode == 0

        # Show last output lines
        lines = r.stdout.strip().split("\n")
        for line in lines[-10:]:
            if line.strip():
                print(f"  {line.strip()[:120]}")

        # Parse score if available
        score = None
        for line in lines:
            if "SCORE:" in line and "%" in line:
                score = line
            if "TOTAL" in line and "%" in line:
                score = line

        print(f"  {'✅' if ok else '❌'} {dt:.0f}s {score or ''}")
        return {"name": name, "ok": ok, "time_s": round(dt, 1), "score": score}
    except subprocess.TimeoutExpired:
        print(f"  ⏰ TIMEOUT dopo {timeout}s")
        return {"name": name, "ok": False, "time_s": timeout, "error": "timeout"}
    except Exception as e:
        print(f"  ❌ ERROR: {e}")
        return {"name": name, "ok": False, "error": str(e)}

def main():
    skip_soak = "--skip-soak" in sys.argv
    skip_bench = "--skip-benchmark" in sys.argv

    print("╔══════════════════════════════════════════╗")
    print("║  FANGBRIDGE V6.5.0 — SPRINT FINALE    ║")
    print("╚══════════════════════════════════════════╝")

    steps = [
        # B1-B4: Quality Gates
        ("B1: Mutation Test", f"python3 {SCRIPTS}/mutation_all.py", 600),
        ("B2: Coverage Report", f"bash {SCRIPTS}/coverage_push.sh", 300),
        ("B3: Full Test Suite (incl. MCP mgmt)", "python3 -m pytest tests/ -q --tb=line", 600),
        ("B4: Mypy Check", "python3 -m mypy src/fangbridge/ --ignore-missing-imports", 60),
    ]

    if not skip_bench:
        steps.append(("C2: Benchmark Gate", f"python3 {SCRIPTS}/benchmark_gate.py", 3600))
    else:
        print("\n⚠️  C2 Benchmark saltato (--skip-benchmark)")

    if not skip_soak:
        steps.append(("C3: Soak Test 1h", f"python3 {SCRIPTS}/soak_test.py", 4200))
    else:
        print("⚠️  C3 Soak saltato (--skip-soak)")

    steps += [
        ("C4: Security Scan", f"python3 {SCRIPTS}/security_scan.py", 120),
        ("D3: Property Tests", f"python3 -m pytest {DEEPSEEK}/tests/test_property_hypothesis.py -q", 120),
    ]

    for name, cmd, timeout in steps:
        result = run_step(name, cmd, timeout)
        RESULTS[name.split(":")[0].strip()] = result

    # Final report
    total_time = time.time() - START_TIME
    all_ok = all(r["ok"] for r in RESULTS.values())

    print(f"\n{'='*60}")
    print("RIEPILOGO FINALE")
    print(f"{'='*60}")
    for name, r in RESULTS.items():
        icon = "✅" if r["ok"] else "❌"
        print(f"  {icon} {name}: {r['time_s']:.0f}s")

    print(f"\n  Tempo totale: {total_time/60:.0f} minuti")
    print(f"  Verdetto: {'✅ TUTTI I GATE SUPERATI' if all_ok else '❌ CI SONO FALLIMENTI'}")

    # Save report
    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "total_time_s": round(total_time, 0),
        "all_passed": all_ok,
        "steps": {k: {"ok": v["ok"], "time_s": v["time_s"], "score": v.get("score")} for k, v in RESULTS.items()}
    }
    with open(f"{REPORTS}/sprint_finale.json", 'w') as f:
        json.dump(report, f, indent=2)
    print(f"\nReport: {REPORTS}/sprint_finale.json")

    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
