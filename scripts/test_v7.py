#!/usr/bin/env python3
"""FangBridge v7.0.0 — TEST SPRINT COMPLETO
Esegue import check, test nuovi moduli, mypy, coverage, quality gates.
Salva report in reports/v7.0.0_sprint.json.
Durata stimata: 10-15 minuti.
"""
import json
import os
import re
import subprocess
import time

DEEPSEEK = os.path.expanduser("~/.deepseek")
REPORTS = f"{DEEPSEEK}/reports"
os.makedirs(REPORTS, exist_ok=True)
os.chdir(DEEPSEEK)

RESULTS = {}
TOTAL_PASSED = 0
TOTAL_FAILED = 0
START = time.time()

def run(name, cmd, timeout=300):
    global TOTAL_PASSED, TOTAL_FAILED
    print(f"\n{'='*60}")
    print(f">>> {name}")
    print(f"{'='*60}")
    t0 = time.time()
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                          timeout=timeout, cwd=DEEPSEEK)
        dt = time.time() - t0
        ok = r.returncode == 0
        lines = r.stdout.strip().split("\n")
        for line in lines[-4:]:
            if line.strip():
                print(f"  {line.strip()[:140]}")
        passed = re.findall(r'(\d+) passed', r.stdout + r.stderr)
        failed = re.findall(r'(\d+) failed', r.stdout + r.stderr)
        errors = re.findall(r'(\d+) error', r.stdout + r.stderr)
        score = re.findall(r'(?:SCORE|TOTAL).*?(\d+\.?\d*)%', r.stdout)
        p = int(passed[-1]) if passed else 0
        f = int(failed[-1]) if failed else 0
        e = int(errors[-1]) if errors else 0
        s = score[-1] if score else None
        TOTAL_PASSED += p
        TOTAL_FAILED += f
        icon = "✅" if (ok and f == 0 and e == 0) else "❌" if not ok else "⚠️"
        print(f"  {icon} {dt:.0f}s | {p}p/{f}f/{e}e" + (f" | {s}%" if s else ""))
        RESULTS[name] = {"ok": ok and f==0 and e==0, "time_s": round(dt,1), "passed": p, "failed": f, "errors": e, "score": s}
    except subprocess.TimeoutExpired:
        print(f"  ⏰ TIMEOUT dopo {timeout}s")
        RESULTS[name] = {"ok": False, "time_s": timeout, "error": "timeout"}

print("╔══════════════════════════════════════════════╗")
print("║  FANGBRIDGE V7.0.0 — TEST SPRINT           ║")
print("╚══════════════════════════════════════════════╝")

# FASE 1: Import verification
run("F1: Import Check (6 new modules)",
    "python3 -c \"import sys; sys.path.insert(0,'src'); "
    "[__import__(m) for m in ["
    "'fangbridge.core.semantic_cache','fangbridge.core.memory_tiers',"
    "'fangbridge.utils.compaction','fangbridge.patterns.debate',"
    "'fangbridge.core.memory_sync','fangbridge.core.plugin_manager']]; "
    "print('All 6 modules imported OK')\"", 30)

# FASE 2: New modules tests
run("F2: New Modules (49 tests)",
    "python3 -m pytest tests/test_semantic_cache.py tests/test_memory_tiers.py "
    "tests/test_compaction.py tests/test_debate_pattern.py "
    "tests/test_memory_sync.py tests/test_plugin_manager.py "
    "-q --tb=line -m 'not slow'", 120)

# FASE 3: Gateway integration test
run("F3: Gateway Integration (cache check)",
    "python3 -m pytest tests/test_gateway.py -q --tb=line", 60)

# FASE 4: Mypy
run("F4: Mypy (0 errors required)",
    "python3 -m mypy src/fangbridge/ --ignore-missing-imports", 60)

# FASE 5: Coverage
run("F5: Coverage Report",
    "bash scripts/coverage_push.sh", 300)

# FASE 6: Full Core Suite
run("F6: Core Suite (fast)",
    "python3 -m pytest tests/test_coverage_push.py tests/test_gateway.py "
    "tests/test_router_async.py tests/test_autonomy.py "
    "tests/test_config.py tests/test_logging.py tests/test_property_math.py "
    "tests/test_semantic_cache.py tests/test_memory_tiers.py "
    "tests/test_compaction.py -q --tb=line", 300)

# FASE 7: E2E + MCP quick
run("F7: E2E + MCP Quick",
    "python3 -m pytest tests/test_e2e_level1.py tests/test_e2e_level2.py "
    "tests/test_e2e_level3.py tests/test_mcp_full_coverage.py "
    "-q --tb=line", 300)

# ═══════════════════════════════════
total_time = time.time() - START
all_ok = all(r.get("ok", False) for r in RESULTS.values())
warnings = sum(1 for r in RESULTS.values() if not r.get("ok", False))

print(f"\n{'='*60}")
print(f"RIEPILOGO v7.0.0 ({total_time/60:.0f} min) — {TOTAL_PASSED}p/{TOTAL_FAILED}f")
print(f"{'='*60}")
for name, r in RESULTS.items():
    icon = "✅" if r.get("ok") else "❌" if r.get("error") else "⚠️"
    detail = f"{r.get('passed',0)}p/{r.get('failed',0)}f"
    print(f"  {icon} {name}: {r.get('time_s',0):.0f}s {detail}")

print(f"\n  Verdetto: {'✅ TUTTO VERDE' if all_ok else '⚠️  ' + str(warnings) + ' warning'}")

report = {
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "version": "v7.0.0",
    "total_time_min": round(total_time/60, 1),
    "total_passed": TOTAL_PASSED,
    "total_failed": TOTAL_FAILED,
    "all_passed": all_ok,
    "phases": {k: {"ok": v.get("ok"), "time_s": v.get("time_s"), "passed": v.get("passed"), "failed": v.get("failed"), "score": v.get("score")} for k,v in RESULTS.items()}
}
with open(f"{REPORTS}/v7.0.0_sprint.json", "w") as f:
    json.dump(report, f, indent=2)
print(f"\nReport: {REPORTS}/v7.0.0_sprint.json")
print("╔══════════════════════════════════════════════╗")
print("║  V7.0.0 SPRINT COMPLETATO                   ║")
print("╚══════════════════════════════════════════════╝")
