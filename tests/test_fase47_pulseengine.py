"""Fase 47: pulseengine Rust prototipo fuori repo (gate avvio/RAM vs Python).

Nessun cargo nei test: gate dichiarato prima, numeri registrati su local-host
(evals/pulseengine_results.json), parita' 4 tool, nessuna wiring runtime
in catalogo/profili (prototipo fuori repo, ADR 0016).
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = json.loads((ROOT / "evals" / "pulseengine_results.json")
                 .read_text(encoding="utf-8"))


def evaluate_gate(rust, parity, gate):
    return bool(all(parity[k] for k in parity if k != "known_divergence")
                and rust["startup_ms"]["median"]
                < gate["rust_startup_median_ms_max"]
                and rust["rss_mb"]["median"]
                < gate["rust_rss_median_mb_max"])


def test_gate_declared_before_and_method():
    assert DOC["gate_declared_before"] == {
        "rust_startup_median_ms_max": 50.0,
        "rust_rss_median_mb_max": 15.0,
        "parity_4_tools_required": True}
    assert DOC["method"]["n_per_runtime"] == 30
    assert DOC["method"]["tools"] == ["pulse_status", "sys_snapshot",
                                       "file_stat", "text_stats"]


def test_recorded_numbers_pass_gate_with_margin():
    assert evaluate_gate(DOC["rust"], DOC["parity"],
                         DOC["gate_declared_before"]) is True
    assert DOC["gate_passed"] is True
    # Margine ampio, non borderline: avvio ~3,2 ms, RSS ~2,4 MB.
    assert DOC["rust"]["startup_ms"]["median"] < 10.0
    assert DOC["rust"]["rss_mb"]["median"] < 5.0
    assert DOC["speedup_startup_median_x"] > 10
    assert DOC["rss_ratio_python_over_rust"] > 3


def test_python_baseline_is_real_and_slower_heavier():
    # Baseline stack reale fang_mcp_common: avvio sopra soglia Rust,
    # RSS sotto 15 MB ma ~5x il binario Rust.
    assert DOC["python"]["startup_ms"]["median"] > 50.0
    assert DOC["python"]["rss_mb"]["median"] < 15.0
    assert (DOC["python"]["startup_ms"]["median"]
            > DOC["rust"]["startup_ms"]["median"])
    assert DOC["python"]["rss_mb"]["median"] > DOC["rust"]["rss_mb"]["median"]


def test_gate_fails_if_numbers_worse_or_parity_broken():
    gate = DOC["gate_declared_before"]
    slow = json.loads(json.dumps(DOC["rust"]))
    slow["startup_ms"]["median"] = 60.0
    assert evaluate_gate(slow, DOC["parity"], gate) is False
    heavy = json.loads(json.dumps(DOC["rust"]))
    heavy["rss_mb"]["median"] = 20.0
    assert evaluate_gate(heavy, DOC["parity"], gate) is False
    broken = dict(DOC["parity"], text_stats_equal=False)
    assert evaluate_gate(DOC["rust"], broken, gate) is False


def test_no_runtime_wiring_in_catalog_or_profiles():
    candidates = [ROOT / "mcp-catalog.json",
                  *sorted((ROOT / "mcp-profiles").glob("*.json"))]
    for path in candidates:
        if path.is_file():
            text = path.read_text(encoding="utf-8").lower()
            assert "pulseengine" not in text, path
    assert DOC["wiring"].startswith("nessuno")
