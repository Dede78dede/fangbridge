#!/usr/bin/env python3
"""FangBridge v6.5.0 — VERIFICA COMPLETA (terminale).
Esegue TUTTI i test organizzati per fase.
Salva report in reports/verifica_completa.json.

Durata stimata: 15-25 minuti.
Uso: python3 ~/.deepseek/scripts/verifica.py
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
TOTAL_PASSED = 0
TOTAL_FAILED = 0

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

# ═══════════════════════════════════════════
print("╔══════════════════════════════════════════════╗")
print("║  FANGBRIDGE V6.5.0 — VERIFICA COMPLETA     ║")
print("╚══════════════════════════════════════════════╝")

# === B1: STATIC ===
run("B1: Mypy (0 errori richiesti)",
    "python3 -m mypy src/fangbridge/ --ignore-missing-imports", 60)

# === B2: CORE ===
run("B2: Core (241 test)",
    "python3 -m pytest tests/test_coverage_push.py tests/test_gateway.py tests/test_router_async.py tests/test_autonomy.py tests/test_config.py tests/test_logging.py tests/test_property_math.py -q --tb=line", 300)

# === B3: PATTERNS ===
run("B3: Patterns (57 test)",
    "python3 -m pytest tests/test_sequential_pattern.py tests/test_roma_pattern.py tests/test_mixture_pattern.py tests/test_distillation_pattern.py tests/test_work_dispatcher.py -q --tb=line", 180)

# === B4: TUI + SYSTEM ===
run("B4: TUI + System (49 test)",
    "python3 -m pytest tests/test_tui.py tests/test_tui_rendering.py tests/test_tui_comprehensive.py tests/test_system_ops.py tests/test_system_ops_full.py tests/test_scheduler.py tests/test_scheduler_hands.py -q --tb=line", 120)

# === B5: INTEGRATION ===
run("B5: Integration (99 test)",
    "python3 -m pytest tests/test_embedding_coverage.py tests/test_engram_deep.py tests/test_wikillm_bridge.py tests/test_integration_chains.py tests/test_final_integration.py tests/test_full_chain.py tests/test_cross_module_all.py -q --tb=line", 300)

# === B6: MCP ===
run("B6: MCP Servers (518 test)",
    "python3 -m pytest tests/test_mcp_all_servers.py tests/test_mcp_management.py tests/test_mcp_full_coverage.py tests/test_mcp_real_coverage.py tests/test_mcp_server_coverage.py -q --tb=line", 300)

# === B7: E2E ===
run("B7: E2E 3 livelli (11 test)",
    "python3 -m pytest tests/test_e2e_level1.py tests/test_e2e_level2.py tests/test_e2e_level3.py -q --tb=line", 180)

# === B8: PROPERTY ===
run("B8: Property (31 test)",
    "python3 -m pytest tests/test_property_full.py tests/test_property_hypothesis.py tests/test_property_more.py tests/test_property.py tests/test_property_extended.py -q --tb=line", 180)

# === B9: EDGE + STRESS ===
run("B9: Edge + Stress (155 test)",
    "python3 -m pytest tests/test_massive_edge.py tests/test_stress.py tests/test_benchmark_ops.py tests/test_code_quality.py -q --tb=line", 300)

# === B10: CLAW + DAEMON ===
run("B10: Claw + Daemon (15 test)",
    "python3 -m pytest tests/test_claw_coverage.py tests/test_daemon_systemd.py -q --tb=line", 60)

# === B11: JULES + ONNX ===
run("B11: Jules + ONNX (5 test)",
    "python3 -m pytest tests/test_jules_onnx.py -q --tb=line", 120)

# === B12: API + SSE ===
run("B12: API + SSE (4 test)",
    "python3 -m pytest tests/test_api_sse.py -q --tb=line", 60)

# === B13: DOCTEST ===
run("B13: Doctest (3 test)",
    "python3 -m pytest tests/test_doctests_all.py -q --tb=line", 30)

# === B14: COVERAGE ===
run("B14: Coverage Report",
    "bash scripts/coverage_push.sh", 300)

# === B15: MEMORY (ONNX lento, separato) ===
run("B15: Memory Coverage (22 test)",
    "python3 -m pytest tests/test_memory_coverage.py -q --tb=line", 300)

# ═══════════════════════════════════════════
# REPORT
# ═══════════════════════════════════════════
total_time = time.time() - START
all_ok = all(r.get("ok", False) for r in RESULTS.values())
warnings = sum(1 for r in RESULTS.values() if not r.get("ok", False))

print(f"\n{'='*60}")
print(f"RIEPILOGO ({total_time/60:.0f} min) — {TOTAL_PASSED}p/{TOTAL_FAILED}f")
print(f"{'='*60}")
for name, r in RESULTS.items():
    icon = "✅" if r.get("ok") else "❌" if r.get("error") else "⚠️"
    detail = f"{r.get('passed',0)}p/{r.get('failed',0)}f"
    print(f"  {icon} {name}: {r.get('time_s',0):.0f}s {detail}")

print(f"\n  Totale test: {TOTAL_PASSED + TOTAL_FAILED}")
print(f"  Passati:     {TOTAL_PASSED}")
print(f"  Falliti:     {TOTAL_FAILED}")
print(f"  Fasi verdi:  {sum(1 for r in RESULTS.values() if r.get('ok'))}/{len(RESULTS)}")
print(f"  Verdetto:    {'✅ TUTTO VERDE' if all_ok else '⚠️  ' + str(warnings) + ' warning'}")

report = {
    "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    "total_time_min": round(total_time/60, 1),
    "total_passed": TOTAL_PASSED,
    "total_failed": TOTAL_FAILED,
    "all_passed": all_ok,
    "warnings": warnings,
    "phases": {k: {"ok": v.get("ok"), "time_s": v.get("time_s"), "passed": v.get("passed"), "failed": v.get("failed"), "score": v.get("score")} for k,v in RESULTS.items()}
}
with open(f"{REPORTS}/verifica_completa.json", "w") as f:
    json.dump(report, f, indent=2)
print(f"\nReport: {REPORTS}/verifica_completa.json")
print("╔══════════════════════════════════════════════╗")
print("║  VERIFICA COMPLETA — FINE                   ║")
print("╚══════════════════════════════════════════════╝")
