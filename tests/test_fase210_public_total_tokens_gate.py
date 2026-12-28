import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.lane_allocator import load_config, promotion_gate
CFG = load_config(ROOT)
CELL = "public_evidence_skeleton"

def _pairs(n=10, total_t=540, quality_t=1.0, latency_t=5000,
           critical=False, data_class="public"):
    # Prompt/cache-miss treatment peggiore (evidence), totale migliore.
    return [{"data_class": data_class,
             "control": {"quality": 0.5, "prompt_tokens": 80,
                         "output_tokens": 700, "cache_miss": 80,
                         "turns": 1, "latency_ms": 20000},
             "treatment": {"quality": quality_t, "prompt_tokens": 285,
                           "output_tokens": total_t - 285,
                           "cache_miss": 285, "turns": 1,
                           "latency_ms": latency_t, "critical": critical}}
            for _ in range(n)]

def test_config_adopts_public_total_tokens_cell_eligible_and_promoted_fase211():
    cell = CFG["promotion_cells"][CELL]
    assert CFG["mode"] == "shadow"
    assert cell["enabled"] and cell["data_class"] == "public"
    assert cell["metric"] == "total_tokens" and cell["eligible"] is True
    assert cell["promoted"] is True and cell["evidence_pairs"] == 10

def test_gate_total_tokens_eligible_despite_prompt_increase():
    out = promotion_gate(_pairs(), CFG, cell=CELL)
    assert out["eligible"] and out["metric"] == "total_tokens"
    assert out["benefit_median"] > 0.30 and out["promoted"] is True
    assert not promotion_gate(_pairs(), CFG)["eligible"]  # legacy cache-miss

def test_gate_rejects_internal_low_benefit_and_regressions():
    assert not promotion_gate(_pairs(data_class="internal"), CFG, cell=CELL)["eligible"]
    assert not promotion_gate(_pairs(total_t=750), CFG, cell=CELL)["eligible"]
    assert not promotion_gate(_pairs(quality_t=0.4), CFG, cell=CELL)["eligible"]
    assert not promotion_gate(_pairs(latency_t=30000), CFG, cell=CELL)["eligible"]
    assert not promotion_gate(_pairs(critical=True), CFG, cell=CELL)["eligible"]
    assert not promotion_gate(_pairs(n=9), CFG, cell=CELL)["eligible"]
    assert not promotion_gate(_pairs(), CFG, cell="unknown")["eligible"]

def test_cli_status_exposes_cell(tmp_path):
    out = subprocess.run([sys.executable, str(ROOT / "scripts/fang-lane"), "status"],
                         capture_output=True, text=True, check=True)
    status = json.loads(out.stdout)
    assert status["promotion_cells"][CELL]["metric"] == "total_tokens"
    pairs_file = tmp_path / "pairs.json"
    pairs_file.write_text(json.dumps(_pairs()))
    out = subprocess.run([sys.executable, str(ROOT / "scripts/fang-lane"),
                          "gate", "--cell", CELL, "--file", str(pairs_file)],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout)["eligible"]
