"""Fase227 budget150 osservabile + run reali celle promosse (mock PUBLIC)."""
import json
from pathlib import Path
from fangbridge.footprint_safe import budget_evaluation
from fangbridge.promoted_cell_runs import run_all, score_public
ROOT=Path(__file__).resolve().parents[1]
def test_budget_observable_never_blocking():
    ok=budget_evaluation(4.83,4.96); over=budget_evaluation(200,210)
    assert ok["mode"]=="observable" and ok["blocking"] is False
    assert ok["status"]=="within_budget" and ok["headroom_mib"]>145
    assert over["status"]=="alert_over_budget" and over["blocking"] is False
    base=json.loads((ROOT/"config/baseline-host.json").read_text())
    assert base["budget_observable"]["mode"]=="observable"
    assert base["budget_observable"]["blocking"] is False
def test_score_public_skeleton():
    s=score_public("Risposta 5050. Perche formula. Caveat interi.",["5050"])
    assert s["quality"]==1.0 and s["sections"] and s["words"]<=180
def test_promoted_runs_mock_zero_pay():
    answers=["Risposta 0,618. Perche evidenza. Caveat coincidenza.",
             "Risposta 5050. Perche coppie. Caveat interi.",
             "Risposta primo. Perche resti. Caveat sqrt.",
             "Risposta 1,618. Perche rapporto. Caveat limite.",
             "Risposta 1102,5. Perche composto. Caveat tasse."]
    seq=iter(answers)
    def mock(req):
        assert req["body"]["enable_thinking"] is False
        return {"choices":[{"message":{"content":next(seq)}}],
                "usage":{"prompt_tokens":100,"completion_tokens":30,"total_tokens":130}}
    out=run_all(ROOT,transport=mock)
    assert out["summary"]=={"public_runs":5,"internal_runs":5,"public_ok":5,
      "internal_ok":5,"public_quality_mean":1.0,"internal_quality_mean":1.0,
      "public_total_tokens":650,"critical":0}
    assert all(r["promoted"] for r in out["runs"])
    assert all(r["zero_pay"] for r in out["runs"])
