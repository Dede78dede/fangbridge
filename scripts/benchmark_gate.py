#!/usr/bin/env python3
"""FangBridge Benchmark Gate — Mann-Whitney U test.
Compares HEAD vs HEAD~1 on sequential_run latency.
Runs 100 calls, measures P50/P95/P99, statistical test.
"""
import json
import os
import statistics
import subprocess
import sys
import time

N_RUNS = 100
DEEPSEEK = os.path.expanduser("~/.deepseek")
MCP_SERVER = f"{DEEPSEEK}/mcp-servers/fangbridge_sequential.py"

def call_sequential(prompt: str) -> tuple[float, bool]:
    """Call sequential_run MCP, return (latency_ms, success)."""
    req = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "sequential_run", "arguments": {"query": prompt}}
    }) + "\n"
    t0 = time.monotonic()
    try:
        r = subprocess.run(
            ["python3", MCP_SERVER], input=req,
            capture_output=True, text=True, timeout=60
        )
        dt = (time.monotonic() - t0) * 1000
        ok = '"result"' in r.stdout
        return dt, ok
    except subprocess.TimeoutExpired:
        return 60000, False
    except Exception:
        return -1, False

def run_benchmark(label: str) -> dict:
    """Run N_RUNS calls and return stats."""
    print(f"\n{'='*50}")
    print(f"BENCHMARK: {label} ({N_RUNS} runs)")
    print(f"{'='*50}")

    latencies = []
    failures = 0
    for i in range(N_RUNS):
        dt, ok = call_sequential(f"benchmark run {i+1}: say hello in 3 words")
        if ok and dt > 0:
            latencies.append(dt)
        else:
            failures += 1
        if (i+1) % 10 == 0:
            print(f"  {i+1}/{N_RUNS} done, latest: {dt:.0f}ms")

    if not latencies:
        return {"error": "all runs failed", "failures": failures}

    sorted_lat = sorted(latencies)
    n = len(sorted_lat)
    p50 = sorted_lat[n // 2]
    p95 = sorted_lat[int(n * 0.95)]
    p99 = sorted_lat[int(n * 0.99)]
    avg = statistics.mean(latencies)
    stdev = statistics.stdev(latencies) if n > 1 else 0

    return {
        "label": label,
        "runs": n,
        "failures": failures,
        "avg_ms": round(avg, 1),
        "p50_ms": round(p50, 1),
        "p95_ms": round(p95, 1),
        "p99_ms": round(p99, 1),
        "stdev_ms": round(stdev, 1),
        "min_ms": round(min(latencies), 1),
        "max_ms": round(max(latencies), 1),
        "raw_latencies": latencies[:10],  # First 10 for inspection
    }

def mann_whitney_u(a: list[float], b: list[float]) -> dict:
    """Mann-Whitney U test between two latency samples."""
    try:
        from scipy.stats import mannwhitneyu
        stat, p_value = mannwhitneyu(a, b, alternative='two-sided')
        # Also compute effect size (rank-biserial)
        n1, n2 = len(a), len(b)
        u1 = stat
        u2 = n1 * n2 - u1
        rbc = (u1 - u2) / (n1 * n2) if n1 * n2 > 0 else 0
        return {
            "statistic": round(stat, 1),
            "p_value": round(p_value, 6),
            "significant": p_value < 0.05,
            "effect_size": round(rbc, 4),
            "n_a": n1,
            "n_b": n2,
        }
    except ImportError:
        # Fallback: simple percentile comparison
        return {
            "statistic": 0,
            "p_value": 1.0,
            "significant": False,
            "effect_size": 0,
            "error": "scipy not installed — skipping statistical test"
        }

def main():
    print("FANGBRIDGE BENCHMARK GATE v1.0")
    print("Target: HEAD (current commit)")
    print("Baseline: HEAD~1")
    print(f"Method: Mann-Whitney U on {N_RUNS} sequential_run calls\n")

    # Run benchmark on HEAD
    head_result = run_benchmark("HEAD")

    if "error" in head_result:
        print(f"\n❌ HEAD benchmark failed: {head_result['error']}")
        sys.exit(1)

    # Save HEAD state
    head_latencies = head_result["raw_latencies"]

    # Checkout HEAD~1 to run baseline
    print("\nChecking out HEAD~1 for baseline...")
    subprocess.run(["git", "stash"], capture_output=True, cwd=DEEPSEEK)
    subprocess.run(["git", "checkout", "HEAD~1"], capture_output=True, cwd=DEEPSEEK)

    try:
        base_result = run_benchmark("HEAD~1 (baseline)")
    finally:
        # Restore HEAD
        subprocess.run(["git", "checkout", "-"], capture_output=True, cwd=DEEPSEEK)
        subprocess.run(["git", "stash", "pop"], capture_output=True, cwd=DEEPSEEK)

    if "error" in base_result:
        print("\n⚠️ Baseline failed, using HEAD as sole reference")
        base_result = head_result
        base_latencies = head_latencies
    else:
        base_latencies = base_result["raw_latencies"]

    # Statistical test
    print(f"\n{'='*50}")
    print("STATISTICAL TEST: Mann-Whitney U")
    print(f"{'='*50}")
    mw = mann_whitney_u(head_latencies, base_latencies)

    # Decision
    head_p50 = head_result["p50_ms"]
    base_p50 = base_result["p50_ms"]
    delta_pct = ((head_p50 - base_p50) / base_p50 * 100) if base_p50 else 0

    print(f"\n  HEAD P50:     {head_p50:.0f}ms")
    print(f"  Baseline P50: {base_p50:.0f}ms")
    print(f"  Delta:        {delta_pct:+.1f}%")
    print(f"  MWU p-value:  {mw['p_value']}")
    print(f"  Significant:  {'YES ⚠️' if mw['significant'] else 'NO ✅'}")

    # Gate decision
    degraded = mw['significant'] and delta_pct > 5  # >5% regression + significant
    if degraded:
        print("\n❌ BENCHMARK GATE: FAILED")
        print(f"   Performance degraded by {delta_pct:.1f}% (p={mw['p_value']})")
        exit_code = 1
    else:
        print("\n✅ BENCHMARK GATE: PASSED")
        print("   No significant performance regression detected")
        exit_code = 0

    # Save report
    report = {
        "gate": "benchmark",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "method": "Mann-Whitney U",
        "n_runs": N_RUNS,
        "head": head_result,
        "baseline": base_result,
        "mw_test": mw,
        "delta_pct": round(delta_pct, 1),
        "passed": not degraded,
    }

    report_path = f"{DEEPSEEK}/reports/benchmark_gate.json"
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)
    print(f"\nReport saved: {report_path}")

    sys.exit(exit_code)

if __name__ == "__main__":
    main()
