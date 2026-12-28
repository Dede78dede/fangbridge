#!/usr/bin/env python3
"""FangBridge Health Tracker — per-server health scores, fallback, metrics.
Records success/failure/latency per server. Computes p50/p95/p99.
Persists to ~/.deepseek/data/server_health.json
"""
import fcntl
import json
import os
import statistics
import time

HEALTH_FILE = os.path.expanduser("~/.deepseek/data/server_health.json")
CALLS_LOG = os.path.expanduser("~/.deepseek/logs/mcp_calls.jsonl")

# Health score thresholds
HEALTHY = 70       # Above: normal routing
DEGRADED = 40      # 40-70: deprioritized
FAILING = 40       # Below: skipped unless only option
FAILURE_COOLDOWN = 300  # 5 min cooldown after 3 consecutive failures

def _load() -> dict:
    try:
        with open(HEALTH_FILE + ".lock", "w") as lf:
            fcntl.flock(lf, fcntl.LOCK_SH)
            with open(HEALTH_FILE) as f:
                return json.load(f)
    except Exception:
        return {"servers": {}}

def _save(data: dict):
    """F3-09: lock interprocesso + write atomico (temp + os.replace)."""
    os.makedirs(os.path.dirname(HEALTH_FILE), exist_ok=True)
    with open(HEALTH_FILE + ".lock", "w") as lf:
        fcntl.flock(lf, fcntl.LOCK_EX)
        try:
            tmp = HEALTH_FILE + ".tmp"
            with open(tmp, "w") as f:
                json.dump(data, f, indent=2)
            os.replace(tmp, HEALTH_FILE)
        finally:
            fcntl.flock(lf, fcntl.LOCK_UN)

def _server_entry(servers: dict, name: str) -> dict:
    if name not in servers:
        servers[name] = {
            "calls": 0, "successes": 0, "failures": 0,
            "consecutive_failures": 0, "latencies": [],
            "last_result": None, "last_time": 0, "cooldown_until": 0
        }
    return servers[name]

def record_success(server: str, latency_ms: float = 0):
    data = _load()
    e = _server_entry(data["servers"], server)
    e["calls"] += 1
    e["successes"] += 1
    e["consecutive_failures"] = 0
    e["last_result"] = "success"
    e["last_time"] = time.time()
    if latency_ms > 0:
        e["latencies"].append(latency_ms)
        if len(e["latencies"]) > 100:
            e["latencies"] = e["latencies"][-100:]
    _save(data)

def record_failure(server: str, error: str = ""):
    data = _load()
    e = _server_entry(data["servers"], server)
    e["calls"] += 1
    e["failures"] += 1
    e["consecutive_failures"] += 1
    e["last_result"] = "failure"
    e["last_time"] = time.time()
    e["last_error"] = error[:100]
    # 3 consecutive failures → cooldown 5 min
    if e["consecutive_failures"] >= 3:
        e["cooldown_until"] = time.time() + FAILURE_COOLDOWN
    _save(data)

def get_health(server: str) -> dict:
    data = _load()
    e = data["servers"].get(server, {})
    calls = e.get("calls", 0)
    successes = e.get("successes", 0)

    # Success rate
    success_rate = round(successes / calls * 100, 1) if calls > 0 else 100.0

    # Cooldown penalty
    now = time.time()
    if e.get("cooldown_until", 0) > now:
        success_rate = min(success_rate, 30.0)

    # Score = success rate adjusted by recent failures
    consecutive = e.get("consecutive_failures", 0)
    score = round(success_rate - consecutive * 10, 1)
    score = max(0, min(100, score))

    # Status
    if score >= HEALTHY: status = "healthy"
    elif score >= DEGRADED: status = "degraded"
    else: status = "failing"

    return {
        "server": server,
        "calls": calls,
        "successes": successes,
        "failures": e.get("failures", 0),
        "success_rate": success_rate,
        "consecutive_failures": consecutive,
        "score": score,
        "status": status,
        "last_result": e.get("last_result"),
        "last_error": e.get("last_error", "")[:80],
        "cooldown_active": e.get("cooldown_until", 0) > now
    }

def get_all_health() -> dict:
    data = _load()
    servers = {}
    for name in data["servers"]:
        servers[name] = get_health(name)
    # Sort by score
    return dict(sorted(servers.items(), key=lambda x: -x[1]["score"]))

def is_usable(server: str) -> bool:
    """Should this server be used for routing? (cooldown/failing check)"""
    h = get_health(server)
    # Grace period: server con meno di 3 chiamate è sempre usabile
    # (una singola failure non deve bannare un server nuovo)
    if h["calls"] < 3:
        return True
    return h["status"] != "failing"

# ═══ METRICS (p50/p95/p99) ═══

def get_metrics(server: str = None) -> dict:
    """Compute latency percentiles per server from call log."""
    data = _load()
    metrics = {}

    servers = [server] if server else list(data["servers"].keys())

    for s in servers:
        e = data["servers"].get(s, {})
        lats = e.get("latencies", [])
        if not lats:
            metrics[s] = {"p50": 0, "p95": 0, "p99": 0, "samples": 0}
            continue

        sorted_lats = sorted(lats)
        n = len(sorted_lats)

        def percentile(p):
            idx = min(int(p / 100 * n), n - 1)
            return round(sorted_lats[idx], 1)

        metrics[s] = {
            "p50": percentile(50),
            "p95": percentile(95),
            "p99": percentile(99),
            "avg": round(statistics.mean(lats), 1),
            "max": round(max(lats), 1),
            "samples": n
        }

    # Summary
    all_lats = []
    for s in servers:
        all_lats.extend(data["servers"].get(s, {}).get("latencies", []))

    summary = {}
    if all_lats:
        sorted_all = sorted(all_lats)
        n = len(sorted_all)
        def pct(p):
            return round(sorted_all[min(int(p/100*n), n-1)], 1)
        summary = {
            "p50": pct(50), "p95": pct(95), "p99": pct(99),
            "avg": round(statistics.mean(all_lats), 1),
            "total_samples": n
        }

    return {"per_server": metrics, "summary": summary}

def health_report() -> dict:
    """Full report: health + metrics + status counts."""
    all_health = get_all_health()
    metrics = get_metrics()

    status_counts = {"healthy": 0, "degraded": 0, "failing": 0}
    for h in all_health.values():
        status_counts[h["status"]] += 1

    return {
        "servers_total": len(all_health),
        "status_counts": status_counts,
        "health": all_health,
        "metrics": metrics["summary"]
    }

if __name__ == "__main__":
    report = health_report()
    print(json.dumps(report, ensure_ascii=False, indent=2)[:2000])
