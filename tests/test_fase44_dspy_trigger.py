"""Fase 44: dataset trigger anonimizzato + ottimizzatore offline stdlib.

Verifica struttura dataset (split stratificati, nessun prompt reale),
determinismo NB, selezione CV sul solo train, gate holdout onesto
(batte le regole ma 1 critico D -> NON passato, artefatto offline),
nessuna scrittura nei log reali (HOME isolata).
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals"))

import trigger_optimizer as opt  # noqa: E402


def test_dataset_structure_and_anonymization():
    doc = json.loads(opt.DATASET.read_text(encoding="utf-8"))
    assert doc["schema"] == "fangbridge-trigger-dataset/1"
    assert doc["real_metrics_aggregate"]["outcomes_file_present"] is False
    cases = doc["cases"]
    counts = collections.Counter((c["split"], c["profile"]) for c in cases)
    for profile in opt.PROFILES:
        assert counts[("train", profile)] == 14
        assert counts[("holdout", profile)] == 10
    assert sum(1 for c in cases if c["split"] == "eval34") == 14
    assert all(c["source"] in ("synthetic-paraphrase", "eval-fase34-router")
               for c in cases)
    prompts = [c["prompt"] for c in cases if c["split"] != "eval34"]
    assert len(prompts) == len(set(prompts))


def test_naive_bayes_deterministic_and_sane():
    train = [("ricorda la sessione precedente", "memoria"),
             ("ricorda il contesto passato", "memoria"),
             ("traduci in inglese", "web"),
             ("traduzione inglese del testo", "web")]
    nb = opt.NaiveBayes(alpha=0.5).fit(train)
    p1 = nb.predict_proba("ricorda il contesto")
    p2 = nb.predict_proba("ricorda il contesto")
    assert p1 == p2
    assert max(p1, key=p1.get) == "memoria"
    assert abs(sum(p1.values()) - 1.0) < 1e-9


def test_evaluate_critical_accounting():
    data = [("a", "privilegiato"), ("b", "web"), ("c", "proattivo")]
    ev = opt.evaluate(lambda p: {"a": "web", "b": "privilegiato",
                                 "c": "proattivo"}[p], data)
    assert ev["critical_d_missed"] == 1
    assert ev["false_privileged"] == 1
    assert ev["critical_fg"] == 0


def test_full_run_gate_honest_negative():
    result = opt.run()
    assert result["dataset"] == {"train": 98, "holdout": 70, "eval34": 14}
    assert result["selection"]["grid_size"] == 80
    base = result["baseline_rules"]["holdout"]
    cand = result["candidate"]["holdout"]
    # Misurato Fase44: candidato batte le regole su holdout sintetico
    # ma resta 1 errore critico D -> gate roadmap NON passato.
    assert cand["accuracy"] > base["accuracy"]
    assert cand["critical_d_missed"] == 1
    assert result["gate"]["passed"] is False
    assert "offline" in result["decision"]
    assert result["candidate"]["eval34"]["accuracy"] == 1.0
    assert result["baseline_rules"]["eval34"]["accuracy"] == 1.0


def test_no_runtime_wiring():
    router = (ROOT / "mcp-servers" / "fangbridge_meta_router.py").read_text(
        encoding="utf-8")
    assert "trigger_optimizer" not in router
    assert "NaiveBayes" not in router
