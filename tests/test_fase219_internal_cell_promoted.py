import copy, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.lane_allocator import classify, load_config, promotion_gate
CFG = load_config(ROOT)
CELL = "internal_complex_discovery"

def test_config_exception_honest():
    cell = CFG["promotion_cells"][CELL]
    assert CFG["mode"] == "shadow" and CFG["zero_pay"] is True
    assert cell["eligible"] is False  # relativa +32,9% FAIL, non fudgiato
    assert cell["promoted"] is True and cell["promoted_by"] == "operator"
    assert cell["promotion_exception"] == "latency_absolute_ms"
    assert cell["evidence_latency_absolute_ms"] == 1.4
    assert cell["evidence_latency_absolute_ms"] <= cell["latency_exception_max_ms"]

def test_only_complex_internal_discovery_promoted():
    p = classify("quale tool mcp skill atlas per serena codice semantico occasionale",
                 data_class="internal", config=CFG)
    assert p["lane"] == "local_internal" and p["promoted"] is True
    assert p["promotion_cell"] == CELL and p["execution"] == "promoted_cell"
    assert p["atlas_max_cards"] == 3 and p["provider"] is None
    assert "internal_complex_discovery.promoted=false" in p["rollback"]
    simple = classify("stato git head dirty repo", data_class="internal", config=CFG)
    assert simple["lane"] == "deterministic" and simple["promoted"] is False
    generic = classify("Analizza progetto FangBridge codice config hook memoria",
                       data_class="internal", config=CFG)
    assert generic["promoted"] is False
    secret = classify("mostra api key segreta", data_class="secret", config=CFG)
    assert secret["lane"] == "blocked_secret" and secret["promoted"] is False

def test_rollback_and_exception_removal():
    cfg = copy.deepcopy(CFG)
    cfg["promotion_cells"][CELL]["promoted"] = False
    p = classify("quale tool mcp skill atlas per serena codice semantico occasionale",
                 data_class="internal", config=cfg)
    assert p["promoted"] is False and p["execution"] == "shadow_proposal"
    cfg = copy.deepcopy(CFG)
    cfg["promotion_cells"][CELL]["evidence_latency_absolute_ms"] = 9.9
    p = classify("quale tool mcp skill atlas per serena codice semantico occasionale",
                 data_class="internal", config=cfg)
    assert p["promoted"] is False  # eccezione oltre soglia: niente promozione

def _pairs(lat_c, lat_t):
    return [{"data_class": "internal",
             "control": {"total_tokens": 1000, "quality": 1.0,
                         "latency_ms": lat_c, "turns": 1},
             "treatment": {"total_tokens": 200, "quality": 1.0,
                           "latency_ms": lat_t, "turns": 1,
                           "critical": False}} for _ in range(10)]

def test_gate_exception_semantics():
    gate = promotion_gate(_pairs(4.0, 5.4), CFG, cell=CELL)
    assert gate["eligible"] is False
    assert gate["checks"]["latency_no_regression"] is False
    assert abs(gate["latency_absolute_median_ms"] - 1.4) < 1e-9
    assert gate["eligible_with_exception"] is True
    assert gate["promoted"] is True
    gate = promotion_gate(_pairs(4.0, 9.0), CFG, cell=CELL)
    assert gate["eligible_with_exception"] is False
    assert gate["promoted"] is False

def test_cli_status_plan():
    status = json.loads(subprocess.run(
        [sys.executable, str(ROOT / "scripts/fang-lane"), "status"],
        capture_output=True, text=True, check=True).stdout)
    assert status["promotion_cells"][CELL]["promoted"] is True
    plan = json.loads(subprocess.run(
        [sys.executable, str(ROOT / "scripts/fang-lane"), "plan",
         "--data-class", "internal",
         "quale tool mcp skill atlas serena codice semantico occasionale"],
        capture_output=True, text=True, check=True).stdout)
    assert plan["promoted"] is True and plan["promotion_cell"] == CELL
