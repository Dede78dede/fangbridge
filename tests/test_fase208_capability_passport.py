import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.capability_passport import (egress_decision, envelope_check,
    get_passport, negative_registry, probe_zero_pay, promotion_readiness,
    status, validate_registry)
from fangbridge.lane_allocator import classify, load_config, promotion_gate

def test_registry_valid_deepseek_codewhale_negative():
    out = validate_registry(root=ROOT)
    assert out["ok"] and out["passports"] >= 15
    ds = get_passport("deepseek-v4-pro-codewhale", ROOT)
    assert "zero_pay_blocked_no_credit" in ds["negative"]
    assert "mcp_attach_mid_session_not_demonstrated" in get_passport("codewhale-0.10.5", ROOT)["negative"]

def test_egress_matrix_default_deny():
    assert egress_decision("inferway-provider", "public", "inferway-api", "explore")["allowed"]
    assert not egress_decision("inferway-provider", "internal", "inferway-api", "explore")["allowed"]
    assert not egress_decision("deepseek-v4-pro-codewhale", "secret", "api.deepseek.com", "chat")["allowed"]
    assert not egress_decision("unknown", "public", "local")["allowed"]

def test_envelope_fragment_and_ram():
    out = envelope_check("inferway-provider", tokens=2700, timeout_s=30)
    assert not out["fits"] and out["fragments"] == 3
    ram = envelope_check("inferway-provider", ram_mb=500)
    assert ram["action"] == "reduce_or_serialize_ram"

def test_probe_zero_pay_local_no_network():
    out = probe_zero_pay(ROOT)
    assert out["network_calls"] == out["provider_calls"] == 0
    assert out["secret_values_read"] == 0 and out["promoted"] is False
    assert out["probes"]["lane-allocator"]["ok"]

def test_lane_and_promotion_readiness_gate10():
    cfg = load_config(ROOT)
    plan = classify("confronta 6174/9990 con 1/phi Kaprekar", config=cfg)
    assert plan["passport"]["known"] and plan["egress"]["allowed"]
    pairs = [{"control": {"quality": 1.0, "cache_miss": 1000, "turns": 3, "latency_ms": 1000},
              "treatment": {"quality": 1.0, "cache_miss": 850, "turns": 3, "latency_ms": 900}}
             for _ in range(10)]
    ready = promotion_readiness("inferway-provider", promotion_gate(pairs, cfg))
    assert ready["eligible"] and ready["promoted"] is False

def test_negative_registry_and_cli():
    assert any(x["id"] == "malibu-provider" for x in negative_registry("429"))
    out = subprocess.run([sys.executable, str(ROOT / "scripts/fang-passport"), "status"],
                         capture_output=True, text=True, check=True)
    data = json.loads(out.stdout)
    assert data["zero_pay"] and data["validation"]["ok"]
    assert status(ROOT)["mode"] == "shadow"
