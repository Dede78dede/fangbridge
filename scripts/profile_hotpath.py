#!/usr/bin/env python3
"""FangBridge Hot Path Profiler — cProfile + memory tracking.

Usage: python3 scripts/profile_hotpath.py [--all] [--memory] [--gateway]
"""
import cProfile
import io
import os
import pstats
import sys
import time

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

def profile_memory_operations():
    """Profile memory store + search + decay."""
    from fangbridge.core.memory import get_memory

    mem = get_memory()

    # Profile store
    pr = cProfile.Profile()
    pr.enable()
    for i in range(100):
        mem.store(f"test memory {i}")
    pr.disable()

    s = io.StringIO()
    ps = pstats.Stats(pr, stream=s).sort_stats('cumulative')
    ps.print_stats(10)
    print("=== Memory Store (100 ops) ===")
    print(s.getvalue())

    # Profile search
    pr2 = cProfile.Profile()
    pr2.enable()
    for i in range(20):
        mem.search("test")
    pr2.disable()

    s2 = io.StringIO()
    ps2 = pstats.Stats(pr2, stream=s2).sort_stats('cumulative')
    ps2.print_stats(5)
    print("=== Memory Search (20 ops) ===")
    print(s2.getvalue())

def measure_ram():
    """Measure current process RAM."""
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if "VmRSS" in line:
                    rss_kb = int(line.split()[1])
                    return rss_kb // 1024
    except Exception:
        pass
    return 0

def profile_gateway():
    """Profile gateway routing (no actual LLM call)."""
    from fangbridge.core.gateway import get_gateway

    gw = get_gateway()

    # Profile routing decision
    pr = cProfile.Profile()
    pr.enable()
    for i in range(1000):
        gw._best_free()
    pr.disable()

    s = io.StringIO()
    ps = pstats.Stats(pr, stream=s).sort_stats('cumulative')
    ps.print_stats(5)
    print("=== Gateway Routing (1000 ops) ===")
    print(s.getvalue())

def document_ram():
    """Document RAM usage per module."""
    import subprocess

    print("=== RAM Documentation ===")
    print(f"Current process RSS: {measure_ram()} MB")

    # Measure subprocess overhead
    base = os.path.expanduser("~/.deepseek/mcp-servers")
    servers = ["fangbridge_memory", "fangbridge_semantic_router", "fangbridge_balance_manager"]

    for srv in servers:
        p = subprocess.Popen(
            ["python3", f"{base}/{srv}.py"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        time.sleep(1)
        try:
            with open(f"/proc/{p.pid}/status") as f:
                for line in f:
                    if "VmRSS" in line:
                        rss = int(line.split()[1]) // 1024
                        print(f"  {srv}: {rss} MB")
        except Exception:
            print(f"  {srv}: N/A")
        p.terminate()

    # Async module memory
    from fangbridge.core.memory import get_memory
    mem = get_memory()
    print(f"  async memory (import): {measure_ram()} MB (total process)")

if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("--all", action="store_true")
    p.add_argument("--memory", action="store_true")
    p.add_argument("--gateway", action="store_true")
    args = p.parse_args()

    if args.all or args.memory:
        profile_memory_operations()
    if args.all or args.gateway:
        profile_gateway()
    document_ram()
