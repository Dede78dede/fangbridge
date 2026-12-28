#!/usr/bin/env python3
"""FangBridge Quality Gates — B1-B4 only (no soak/benchmark).
Esegue mutation, coverage, test suite, e mypy in sequenza.
Uso: python3 scripts/quality_gates.py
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

def run_step(name, command, timeout=600):
    print(f"\n{'='*60}")
    print(f"> {name}")
    print(f"{'='*60}")
    t0 = time.time()
    try:
        r = subprocess.run(command, shell=True, capture_output=True, text=True,
                          timeout=timeout, cwd=DEEPSEEK)
        dt = time.time() - t0
        ok = r.returncode == 0

        lines = r.stdout.strip().split("\n")
        for line in lines[-8:]:
            if line.strip():
                print(f"  {line.strip()[:130]}")

        score = None
        for line in lines:
            if "SCORE:" in line and "%" in line:
                score = line.strip()
            if "TOTAL" in line and "%" in line:
                score = line.strip()

        print(f"  {'✅' if ok else '❌'} {dt:.0f}s {score or ''}")
        RESULTS[name] = {"ok": ok, "time_s": round(dt,1), "score": score}
        return ok
    except subprocess.TimeoutExpired:
        print(f"  ⏰ TIMEOUT dopo {timeout}s")
        RESULTS[name] = {"ok": False, "time_s": timeout, "error": "timeout"}
        return False

def main():
    print("╔══════════════════════════════════════════╗")
    print("║  FANGBRIDGE — QUALITY GATES B1-B4      ║")
    print("╚══════════════════════════════════════════╝")

    steps = [
        ("B1: Mutation Test", f"python3 {SCRIPTS}/mutation_all.py", 900),
        ("B2: Coverage Report", f"bash {SCRIPTS}/coverage_push.sh", 300),
        ("B3a: Core", "python3 -m pytest tests/test_memory_coverage.py tests/test_gateway.py tests/test_router_async.py tests/test_autonomy.py tests/test_config.py tests/test_logging.py tests/test_property_math.py tests/test_coverage_push.py -q --tb=line", 200),
        ("B3b: Patterns+Work", "python3 -m pytest tests/test_sequential_pattern.py tests/test_roma_pattern.py tests/test_mixture_pattern.py tests/test_distillation_pattern.py tests/test_work_dispatcher.py -q --tb=line", 150),
        ("B3c: TUI+System", "python3 -m pytest tests/test_tui.py tests/test_tui_advanced.py tests/test_tui_comprehensive.py tests/test_system_ops.py tests/test_system_ops_full.py tests/test_scheduler.py tests/test_scheduler_hands.py tests/test_ram_stress.py -q --tb=line", 100),
        ("B3d1: Integration Fast", "python3 -m pytest tests/test_engram_deep.py tests/test_wikillm_bridge.py tests/test_integration_chains.py tests/test_final_integration.py tests/test_full_chain.py tests/test_cross_module_all.py tests/test_memory_tiers.py -q --tb=line", 200),
        ("B3d2: Embedding ONNX", "python3 -m pytest tests/test_embedding_coverage.py -q --tb=line", 300),
        ("B3e: MCP Servers", "python3 -m pytest tests/test_mcp_all_servers.py tests/test_mcp_management.py tests/test_mcp_full_coverage.py tests/test_mcp_real_coverage.py tests/test_mcp_server_coverage.py -q --tb=line", 300),
        ("B3f: Property+Edge", "python3 -m pytest tests/test_property_full.py tests/test_property_hypothesis.py tests/test_massive_edge.py tests/test_stress.py tests/test_benchmark_ops.py tests/test_code_quality.py tests/test_orchestrator_manager.py tests/test_crud.py -q --tb=line", 300),
        ("B3g: E2E Tests", "python3 -m pytest tests/test_e2e_level1.py tests/test_e2e_level2.py tests/test_e2e_level3.py -q --tb=line", 300),
        ("B3h: Extra 1", "python3 -m pytest tests/test_all_mcp_tools.py tests/test_async_memory.py tests/test_batch1.py tests/test_batch2.py tests/test_benchmark.py tests/test_breaker_states.py tests/test_code_intel.py tests/test_code_intel_advanced.py tests/test_code_intel_coverage.py tests/test_concurrent.py tests/test_config_advanced.py tests/test_critical.py tests/test_defense_edge.py tests/test_defense_policy.py tests/test_doctests_all.py tests/test_documentation.py tests/test_edge_cases.py tests/test_edge_combined.py tests/test_embedding.py tests/test_embedding_advanced.py tests/test_code_intel_full.py tests/test_embedding_final.py tests/test_embedding_onnx.py tests/test_embedding_onnx_mock.py tests/test_engram_tui_integration.py tests/test_compaction.py tests/test_error_handling.py -q --tb=line", 200),
        ("B3i: Extra 2", "python3 -m pytest tests/test_gateway_advanced.py tests/test_gateway_coverage.py tests/test_gateway_edge.py tests/test_gateway_fallback.py tests/test_gateway_final.py tests/test_git_integrity.py tests/test_hands_agents_tools.py tests/test_import_gateway.py tests/test_import_memory.py tests/test_import_router.py tests/test_integration_cross.py tests/test_legacy_final.py tests/test_legacy_servers.py tests/test_legacy_servers_b2.py tests/test_legacy_servers_b3.py tests/test_logging_edge.py tests/test_math_coverage.py tests/test_math_jit.py tests/test_math_mutation_killers.py tests/test_math_rigor.py tests/test_mcp_adapter.py tests/test_mcp_edge.py tests/test_mcp_final.py tests/test_mcp_quick.py tests/test_mcp_stdio.py -q --tb=line", 200),
        ("B3j: Extra 3", "python3 -m pytest tests/test_mcp_tools.py tests/test_memory.py tests/test_memory_chunking.py tests/test_memory_deep.py tests/test_memory_edge.py tests/test_memory_semantic.py tests/test_mocks.py tests/test_monitoring.py tests/test_numerical.py tests/test_patterns_all.py tests/test_pint.py tests/test_property.py tests/test_property_more.py tests/test_quick.py tests/test_router.py tests/test_router_advanced.py tests/test_router_learn.py tests/test_security.py tests/test_sequential_variants.py tests/test_session_async.py tests/test_session_context.py tests/test_session_persist.py tests/test_system_ops_advanced.py tests/test_system_ops_coverage.py tests/test_tui_cli.py -q --tb=line", 200),
        ("B4: Mypy Check", "python3 -m mypy src/fangbridge/ --ignore-missing-imports", 60),
    ]

    for name, cmd, timeout in steps:
        run_step(name, cmd, timeout)

    total_time = time.time() - RESULTS.get(list(RESULTS.keys())[0], {}).get('time_s', 0) if RESULTS else 0
    all_ok = all(r["ok"] for r in RESULTS.values())

    print(f"\n{'='*60}")
    print("RIEPILOGO")
    print(f"{'='*60}")
    for name, r in RESULTS.items():
        icon = "✅" if r["ok"] else "❌"
        print(f"  {icon} {name}: {r['time_s']:.0f}s")

    print(f"\n  Verdetto: {'✅ TUTTI I GATE SUPERATI' if all_ok else '❌ FALLIMENTI'}")

    report = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "all_passed": all_ok,
        "steps": {k: {"ok": v["ok"], "time_s": v["time_s"], "score": v.get("score")} for k,v in RESULTS.items()}
    }
    with open(f"{REPORTS}/quality_gates.json", 'w') as f:
        json.dump(report, f, indent=2)
    print(f"\nReport: {REPORTS}/quality_gates.json")
    return 0 if all_ok else 1

if __name__ == "__main__":
    sys.exit(main())
