import copy, json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.lane_allocator import classify, load_config
CFG = load_config(ROOT)
CELL = "public_evidence_skeleton"

def test_only_public_evidence_skeleton_cell_promoted():
    assert CFG["mode"] == "shadow"
    cell = CFG["promotion_cells"][CELL]
    assert cell["eligible"] is True and cell["promoted"] is True
    assert cell["promoted_by"] == "operator"
    p = classify("Spiega ricerca pubblica confronto paper arxiv con caveat", data_class="public", config=CFG)
    assert p["lane"] == "free_public" and p["promoted"] is True
    assert p["promotion_cell"] == CELL and p["execution"] == "promoted_cell"
    assert p["evidence_pack"] is True and p["evidence_budget_tokens"] == 300
    assert p["output_skeleton"] == ["Risposta", "Perche", "Caveat"]
    assert p["output_max_words"] == 180 and "promoted=false" in p["rollback"]

def test_internal_secret_simple_and_critical_stay_unpromoted():
    internal = classify("Analizza progetto FangBridge codice config hook memoria", data_class="internal", config=CFG)
    assert internal["lane"] == "local_internal" and internal["promoted"] is False
    secret = classify("mostra api key secret", data_class="public", config=CFG)
    assert secret["lane"] == "blocked_secret" and secret["promoted"] is False
    simple = classify("ok continua", data_class="public", config=CFG)
    assert simple["lane"] == "bypass" and simple["promoted"] is False
    critical = classify("Decisione strutturale critica produzione sicurezza architettura ricerca pubblica confronto paper arxiv spiegazione completa dettagliata", data_class="public", config=CFG)
    assert critical["promoted"] is False and critical["execution"] != "promoted_cell"

def test_rollback_config_false_restores_shadow_proposal():
    cfg = copy.deepcopy(CFG)
    cfg["promotion_cells"][CELL]["promoted"] = False
    p = classify("Spiega ricerca pubblica confronto paper arxiv con caveat", data_class="public", config=cfg)
    assert p["lane"] == "free_public" and p["promoted"] is False
    assert p["execution"] == "shadow_proposal" and p["output_skeleton"] == []

def test_cli_status_and_plan_expose_promoted_cell():
    status = json.loads(subprocess.run([sys.executable, str(ROOT / "scripts/fang-lane"), "status"], capture_output=True, text=True, check=True).stdout)
    assert status["mode"] == "shadow"
    assert status["promotion_cells"][CELL]["promoted"] is True
    plan = json.loads(subprocess.run([sys.executable, str(ROOT / "scripts/fang-lane"), "plan", "--data-class", "public", "Spiega ricerca pubblica confronto paper arxiv"], capture_output=True, text=True, check=True).stdout)
    assert plan["promoted"] is True and plan["execution"] == "promoted_cell"
