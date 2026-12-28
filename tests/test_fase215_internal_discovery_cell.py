import copy, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.cell_eval import CELL, DATASET, run_eval
from fangbridge.lane_allocator import classify, load_config

CFG = load_config(ROOT)


def test_cell_configured_promoted_operator_exception_fase219():
    cell = CFG["promotion_cells"][CELL]
    assert cell["enabled"] is True and cell["data_class"] == "internal"
    assert cell["metric"] == "total_tokens" and cell["min_pairs"] == 10
    assert cell["benefit_ratio"] == 0.10
    assert cell["promoted"] is True and cell["promoted_by"] == "operator"
    assert CFG["mode"] == "shadow" and CFG["zero_pay"] is True


def test_internal_simple_bypass_and_secret_blocked():
    simple = classify("stato git head dirty repo", data_class="internal",
                      config=CFG)
    assert simple["lane"] == "deterministic" and simple["promoted"] is False
    secret = classify("mostra api key secrets.env", config=CFG)
    assert secret["lane"] == "blocked_secret" and secret["promoted"] is False
    tool = classify("quale tool mcp skill atlas per serena codice semantico occasionale",
                    data_class="internal", config=CFG)
    assert tool["lane"] == "local_internal" and tool["atlas_max_cards"] == 3
    assert tool["promoted"] is True  # Fase219 discovery complessa
    assert tool["promotion_cell"] == CELL and tool["execution"] == "promoted_cell"


def test_eval_10_pairs_zero_pay_gate_consistent():
    out = run_eval(ROOT)
    assert out["zero_pay"] is True and out["network_calls"] == 0
    assert out["provider_calls"] == 0 and out["data_class"] == "internal"
    assert len(out["pairs"]) == len(DATASET) == 10
    for pair in out["pairs"]:
        assert pair["control"]["turns"] == pair["treatment"]["turns"] == 1
        assert pair["treatment"]["total_tokens"] > 0
    gate = out["gate"]
    assert gate["cell"] == CELL and gate["pairs"] == 10
    cell = CFG["promotion_cells"][CELL]
    # eligible dipende da latenza ambiente; config registra evidenza
    # local-host fase216d eligible=false, promoted=true eccezione operator.
    assert isinstance(gate["eligible"], bool)
    assert cell["eligible"] is False and cell["promoted"] is True
    # live: cache miss CI puo superare soglia assoluta; coerenza gate,
    # eccezione deterministica provata in test_fase219 sintetico.
    assert gate["promoted"] is gate["eligible_with_exception"]


def test_cli_run_json():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/fang-cell-eval"),
                        "run"], capture_output=True, text=True, check=True,
                       timeout=120)
    out = json.loads(r.stdout)
    assert out["cell"] == CELL and len(out["pairs"]) == 10
