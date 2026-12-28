"""Fase223 nightly lotti coverage ratchet test-select."""
from pathlib import Path

from fangbridge.ci_safety import coverage_gate, nightly_batches, select_tests

ROOT = Path(__file__).resolve().parents[1]


def test_nightly_batches_quarantine():
    out = nightly_batches(ROOT)
    assert out["nightly_files"] == sum(len(b) for b in out["batches"])
    assert out["outside_by_category"].get("critical", 0) == 0
    assert set(out["quarantine"]) == {"slow_flaky", "obsolete"}
    flat = [f for b in out["batches"] for f in b]
    assert not (set(flat) & set(out["quarantine"]["slow_flaky"]))
    assert (ROOT / ".github" / "workflows" / "ci-nightly.yml").exists()


def test_coverage_ratchet():
    base = {"percent": 19.5, "perimeters": {}}
    assert coverage_gate(base, 19.4)["ok"] is True
    assert coverage_gate(base, 19.0)["ok"] is False
    assert coverage_gate(base, 25.0)["ok"] is True


def test_select_tests_ast_and_fallback():
    out = select_tests(ROOT, ["src/fangbridge/footprint_safe.py"])
    assert "tests/test_fase222_footprint_safe.py" in out["selected"]
    assert out["fallback_critical"] is False
    out2 = select_tests(ROOT, ["config/tool-catalog.json"])
    assert out2["fallback_critical"] is True
    assert "tests/test_security.py" in out2["selected"]
