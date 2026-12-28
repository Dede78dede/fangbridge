import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.lane_allocator import classify, evidence_pack, load_config, promotion_gate
CFG = load_config(ROOT)

def test_bypass_simple_and_git_deterministic():
    assert classify("ok continua", config=CFG)["lane"] == "bypass"
    p = classify("stato git head dirty repo", config=CFG)
    assert p["lane"] == "deterministic" and p["context_budget_tokens"] == 0

def test_secret_blocked_never_free():
    p = classify("usa la api key nel .env", data_class="public", config=CFG)
    assert p["lane"] == "blocked_secret" and p["provider"] is None

def test_public_math_free_evidence_and_internal_local():
    p = classify("confronta 6174/9990 con 1/phi Kaprekar", config=CFG)
    assert p["lane"] == "free_public" and p["evidence_pack"] and p["provider"]
    q = classify("refactor FangBridge hook Engram nel progetto", config=CFG)
    assert q["lane"] == "local_internal" and q["provider"] is None

def test_meta_router_only_occasional_tool():
    p = classify("quale MCP tool server skill devo attivare per questo task occasionale", config=CFG)
    assert p["meta_router"] and p["atlas_max_cards"] == 3
    assert not classify("stato git", config=CFG)["meta_router"]

def test_zero_pay_critical_no_silent_pay():
    p = classify("decisione strutturale critica architettura sicurezza produzione FangBridge " * 3, config=CFG)
    assert p["lane"] != "pay_critical" and "zero_pay" in p["execution"]

def test_evidence_pack_capped():
    out = evidence_pack([{"x": "y" * 5000}], budget_tokens=50)
    assert out["truncated"] and out["tokens_est"] <= 55 and len(out["sha256"]) == 64

def _pairs(n=10, miss_t=850, quality_t=1.0, latency_t=900, critical=False):
    return [{"control": {"quality": 1.0, "cache_miss": 1000, "turns": 3, "latency_ms": 1000},
             "treatment": {"quality": quality_t, "cache_miss": miss_t, "turns": 3,
                           "latency_ms": latency_t, "critical": critical}}
            for _ in range(n)]

def test_gate_10pct_no_regressions():
    assert promotion_gate(_pairs(), CFG)["eligible"]
    assert not promotion_gate(_pairs(miss_t=950), CFG)["eligible"]       # 5% < 10%
    assert not promotion_gate(_pairs(quality_t=0.8), CFG)["eligible"]   # qualita
    assert not promotion_gate(_pairs(latency_t=1300), CFG)["eligible"]  # latenza
    assert not promotion_gate(_pairs(critical=True), CFG)["eligible"]
    assert not promotion_gate(_pairs(n=3), CFG)["eligible"]             # campioni
    assert promotion_gate(_pairs(), CFG)["promoted"] is False           # gate operator

def test_cli_status_plan():
    out = subprocess.run([sys.executable, str(ROOT / "scripts/fang-lane"), "status"],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout)["promotion_benefit_ratio"] == 0.10
