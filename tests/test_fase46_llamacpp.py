"""Fase 46: benchmark llama.cpp vs Ollama (dataset/scoring/gate).

Nessun modello eseguito nei test: struttura dataset, scoring
deterministico, gate onesto sui numeri registrati Fase 46 (llama 5/8,
mediana warm ~17 s, Ollama rifiutato dal memory-guard -> gate NON
passato, nessuna integrazione runtime), dry-run senza rete/modelli.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evals"))

import llamacpp_benchmark as bench  # noqa: E402


def test_dataset_structure_and_gate_declared():
    doc = bench.load_dataset()
    assert len(doc["tasks"]) == 8
    kinds = {t["kind"] for t in doc["tasks"]}
    assert {"classification", "extraction", "arithmetic",
            "code", "translation", "logic"} <= kinds
    assert doc["settings"] == {"temperature": 0, "seed": 42, "ctx": 512,
                                "max_tokens": 12, "threads_llama": 2}
    assert "authored-by-agent" in doc["provenance"]
    assert doc["gate_promotion"]["llama_median_warm_latency_s_max"] == 5.0


def test_scoring_normalizes_case_and_accents():
    assert bench.score("POSITIVO", ["positivo"])
    assert bench.score("Sì.", ["si"])
    assert bench.score("Torino", ["torino"])
    assert not bench.score("32", ["42"])
    assert not bench.score("Gatto", ["cat"])
    assert not bench.score("No.", ["si"])
    assert not bench.score("", ["42"])


def _records(correct, latencies, error=None):
    return [{"task": f"t{i}", "latency_s": lat,
             "ok": i < correct, "error": error}
            for i, lat in enumerate(latencies)]


def test_gate_fails_on_recorded_fase46_numbers():
    # Numeri reali 2026-12-22 (docs/66): Ollama memory-guard al 1o task,
    # llama 5/8 con latenze warm 14,29-24,49 s.
    ollama = [{"task": "sentiment", "latency_s": 1.52, "ok": False,
               "error": "model requires more system memory (379.7 MiB) "
                        "than is available (284.3 MiB)"}]
    llama = _records(5, [39.06, 21.51, 16.93, 16.99,
                         18.49, 14.29, 15.89, 24.49])
    gate = bench.evaluate_gate(ollama, llama, llama_hwm_mb=206,
                               ollama_required_mb=380)
    assert gate["passed"] is False
    assert gate["llama"]["correct"] == 5
    assert gate["llama"]["median_warm_latency_s"] == 16.99
    assert gate["ollama"]["executed"] == 0
    assert len(gate["reasons"]) >= 3


def test_gate_passes_only_when_llama_clearly_wins():
    ollama = _records(7, [9.0] + [8.0] * 7)
    llama = _records(8, [4.0] + [2.0] * 7)
    gate = bench.evaluate_gate(ollama, llama, llama_hwm_mb=200,
                               ollama_required_mb=380)
    assert gate["passed"] is True and gate["reasons"] == []
    # Accuratezza alta ma latenza sopra soglia: scarto comunque.
    slow = _records(8, [30.0] + [17.0] * 7)
    assert bench.evaluate_gate(ollama, slow)["passed"] is False


def test_dry_run_and_no_runtime_wiring(capsys):
    assert bench.main([]) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["mode"] == "dry-run" and result["tasks"] == 8
    assert result["scoring_selftest"] is True
    # Nessun profilo MCP/catalogo deve referenziare llama.cpp: benchmark
    # offline soltanto, nessun demone nuovo (ADR 0015).
    candidates = [ROOT / "mcp-catalog.json",
                  *sorted((ROOT / "mcp-profiles").glob("*.json"))]
    for path in candidates:
        if path.is_file():
            text = path.read_text(encoding="utf-8").lower()
            for marker in ("llama.cpp", "llama-server", "llamacpp"):
                assert marker not in text, (path, marker)
