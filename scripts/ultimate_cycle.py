#!/usr/bin/env python3
"""FangBridge v6.5.0 — ULTIMATE TEST CYCLE (long runtime, complete).
Esegue TUTTI i test, mutation, coverage, mypy, MCP, E2E, property.
Salva report completo in reports/ultimate_cycle.json.

Durata stimata: 45-90 minuti.
Uso: python3 ~/.deepseek/scripts/ultimate_cycle.py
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
START = time.time()

def run(name, cmd, timeout=600):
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
        for line in lines[-6:]:
            if line.strip():
                print(f"  {line.strip()[:140]}")

        # Extract metrics
        passed = re.findall(r'(\d+) passed', r.stdout + r.stderr)
        failed = re.findall(r'(\d+) failed', r.stdout + r.stderr)
        errors = re.findall(r'(\d+) error', r.stdout + r.stderr)
        score = re.findall(r'(?:SCORE|TOTAL).*?(\d+\.?\d*)%', r.stdout)

        p = int(passed[-1]) if passed else 0
        f = int(failed[-1]) if failed else 0
        e = int(errors[-1]) if errors else 0
        s = score[-1] if score else None

        print(f"  {'✅' if ok and f==0 and e==0 else '❌' if not ok else '⚠️'} {dt:.0f}s | {p}p/{f}f/{e}e" + (f" | {s}%" if s else ""))
        RESULTS[name] = {"ok": ok and f==0 and e==0, "time_s": round(dt,1), "passed": p, "failed": f, "errors": e, "score": s}
    except subprocess.TimeoutExpired:
        print(f"  ⏰ TIMEOUT dopo {timeout}s")
        RESULTS[name] = {"ok": False, "time_s": timeout, "error": "timeout"}

# ═══════════════════════════════════════════
# FASE 1: STATIC ANALYSIS
# ═══════════════════════════════════════════
print("╔══════════════════════════════════════════════╗")
print("║  FASE 1: STATIC ANALYSIS                    ║")
print("╚══════════════════════════════════════════════╝")

run("1A: Mypy Check",
    "python3 -m mypy src/fangbridge/ --ignore-missing-imports", 120)

run("1B: Mypy Ignore Count",
    "grep -r 'type: ignore' src/fangbridge/ --include='*.py' | wc -l", 10)

run("1C: Syntax Check (all .py)",
    "python3 -c \"import glob,py_compile; errors=[]; [errors.append(f) if not py_compile.compile(f, doraise=False) else None for f in glob.glob('src/fangbridge/**/*.py',recursive=True)+glob.glob('mcp-servers/fangbridge_*.py')]; print(f'{len(errors)} syntax errors')\"", 30)

# ═══════════════════════════════════════════
# FASE 2: UNIT + INTEGRATION
# ═══════════════════════════════════════════
print("\n╔══════════════════════════════════════════════╗")
print("║  FASE 2: UNIT + INTEGRATION TESTS           ║")
print("╚══════════════════════════════════════════════╝")

run("2A: Core Modules",
    "python3 -m pytest tests/test_coverage_push.py tests/test_memory_coverage.py tests/test_gateway.py tests/test_router_async.py tests/test_autonomy.py tests/test_config.py tests/test_logging.py tests/test_property_math.py -q --tb=line", 300)

run("2B: Patterns",
    "python3 -m pytest tests/test_sequential_pattern.py tests/test_roma_pattern.py tests/test_mixture_pattern.py tests/test_distillation_pattern.py tests/test_work_dispatcher.py -q --tb=line", 180)

run("2C: TUI + System",
    "python3 -m pytest tests/test_tui.py tests/test_tui_advanced.py tests/test_tui_comprehensive.py tests/test_system_ops.py tests/test_system_ops_full.py tests/test_scheduler.py tests/test_scheduler_hands.py -q --tb=line", 120)

run("2D: Integration Deep",
    "python3 -m pytest tests/test_embedding_coverage.py tests/test_engram_deep.py tests/test_wikillm_bridge.py tests/test_integration_chains.py tests/test_final_integration.py tests/test_full_chain.py tests/test_cross_module_all.py -q --tb=line", 300)

# ═══════════════════════════════════════════
# FASE 3: MCP SERVERS
# ═══════════════════════════════════════════
print("\n╔══════════════════════════════════════════════╗")
print("║  FASE 3: MCP SERVER TESTS                   ║")
print("╚══════════════════════════════════════════════╝")

run("3A: MCP All Servers",
    "python3 -m pytest tests/test_mcp_all_servers.py -q --tb=line", 300)

run("3B: MCP Management",
    "python3 -m pytest tests/test_mcp_management.py -q --tb=line", 300)

run("3C: MCP Full Coverage",
    "python3 -m pytest tests/test_mcp_full_coverage.py -q --tb=line", 180)

run("3D: MCP Real Coverage",
    "python3 -m pytest tests/test_mcp_real_coverage.py -q --tb=line", 300)

run("3E: MCP Server Import",
    "python3 -m pytest tests/test_mcp_server_coverage.py -q --tb=line", 60)

# ═══════════════════════════════════════════
# FASE 4: E2E + PROPERTY + EDGE
# ═══════════════════════════════════════════
print("\n╔══════════════════════════════════════════════╗")
print("║  FASE 4: E2E + PROPERTY + EDGE              ║")
print("╚══════════════════════════════════════════════╝")

run("4A: E2E Level 1-3",
    "python3 -m pytest tests/test_e2e_level1.py tests/test_e2e_level2.py tests/test_e2e_level3.py -q --tb=line", 180)

run("4B: Property Tests",
    "python3 -m pytest tests/test_property_full.py tests/test_property_hypothesis.py tests/test_property_more.py tests/test_property.py -q --tb=line", 180)

run("4C: Edge + Stress",
    "python3 -m pytest tests/test_massive_edge.py tests/test_stress.py tests/test_benchmark_ops.py tests/test_code_quality.py -q --tb=line", 300)

# ═══════════════════════════════════════════
# FASE 5: MUTATION + COVERAGE
# ═══════════════════════════════════════════
print("\n╔══════════════════════════════════════════════╗")
print("║  FASE 5: MUTATION + COVERAGE                ║")
print("╚══════════════════════════════════════════════╝")

run("5A: Coverage Report",
    "bash scripts/coverage_push.sh", 300)

run("5B: Mutation Test",
    "python3 scripts/mutation_all.py", 900)

# ═══════════════════════════════════════════
# FASE 6: EXTRA (tutti i file rimanenti)
# ═══════════════════════════════════════════
print("\n╔══════════════════════════════════════════════╗")
print("║  FASE 6: EXTRA (tutti i file rimanenti)     ║")
print("╚══════════════════════════════════════════════╝")

run("6A: All Remaining Tests",
    "python3 -m pytest tests/ -q --tb=line --ignore=tests/test_mcp_all_servers.py --ignore=tests/test_mcp_management.py --ignore=tests/test_mcp_full_coverage.py --ignore=tests/test_mcp_real_coverage.py --ignore=tests/test_mcp_server_coverage.py --ignore=tests/test_e2e_level1.py --ignore=tests/test_e2e_level2.py --ignore=tests/test_e2e_level3.py --ignore=tests/test_coverage_push.py --ignore=tests/test_memory_coverage.py --ignore=tests/test_gateway.py --ignore=tests/test_router_async.py --ignore=tests/test_autonomy.py --ignore=tests/test_config.py --ignore=tests/test_logging.py --ignore=tests/test_property_math.py --ignore=tests/test_sequential_pattern.py --ignore=tests/test_roma_pattern.py --ignore=tests/test_mixture_pattern.py --ignore=tests/test_distillation_pattern.py --ignore=tests/test_work_dispatcher.py --ignore=tests/test_tui.py --ignore=tests/test_tui_advanced.py --ignore=tests/test_tui_comprehensive.py --ignore=tests/test_system_ops.py --ignore=tests/test_system_ops_full.py --ignore=tests/test_scheduler.py --ignore=tests/test_scheduler_hands.py --ignore=tests/test_embedding_coverage.py --ignore=tests/test_engram_deep.py --ignore=tests/test_wikillm_bridge.py --ignore=tests/test_integration_chains.py --ignore=tests/test_final_integration.py --ignore=tests/test_full_chain.py --ignore=tests/test_cross_module_all.py --ignore=tests/test_property_full.py --ignore=tests/test_property_hypothesis.py --ignore=tests/test_property_more.py --ignore=tests/test_property.py --ignore=tests/test_massive_edge.py --ignore=tests/test_stress.py --ignore=tests/test_benchmark_ops.py --ignore=tests/test_code_quality.py", 600)

# ═══════════════════════════════════════════
# REPORT
# ═══════════════════════════════════════════
total_time = time.time() - START
all_ok = all(r.get("ok", False) for r in RESULTS.values())
warning = sum(1 for r in RESULTS.values() if not r.get("ok", False))

print(f"\n{'='*60}")
print(f"RIEPILOGO FINALE ({total_time/60:.0f} min)")
print(f"{'='*60}")
for name, r in RESULTS.items():
    icon = "✅" if r.get("ok") else "❌" if r.get("error") else "⚠️"
    detail = f"{r.get('passed',0)}p/{r.get('failed',0)}f/{r.get('errors',0)}e"
    print(f"  {icon} {name}: {r.get('time_s',0):.0f}s {detail}")

print(f"\n  Totale: {len(RESULTS)} fasi")
print(f"  Passate: {sum(1 for r in RESULTS.values() if r.get('ok'))}")
print(f"  Con warning: {warning}")
print(f"  Verdetto: {'✅ TUTTO VERDE' if all_ok else '⚠️  ' + str(warning) + ' warning'}")

report = {
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "total_time_min": round(total_time/60, 1),
    "all_passed": all_ok,
    "warnings": warning,
    "phases": {k: {"ok": v.get("ok"), "time_s": v.get("time_s"), "passed": v.get("passed"), "failed": v.get("failed"), "score": v.get("score")} for k,v in RESULTS.items()}
}
with open(f"{REPORTS}/ultimate_cycle.json", "w") as f:
    json.dump(report, f, indent=2)
print(f"\nReport: {REPORTS}/ultimate_cycle.json")
print("╔══════════════════════════════════════════════╗")
print("║  ULTIMATE CYCLE COMPLETATO                  ║")
print("╚══════════════════════════════════════════════╝")
