"""Fase 45: RAG simbolico Kaprekar FTS5+simboli, citazioni/stato sempre.

Corpus reale ~/kaprekar1 su local-host (gate recall@5 >= 0.80 su 30 query
authored-by-agent dichiarate); in CI corpus assente -> skip del gate,
unit su corpus sintetico. sqlite-vec assente/non adottato (docs/65).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "mcp-servers"))
from fangbridge.utils import kaprekar_rag  # noqa: E402


def _synthetic_corpus(tmp_path: pathlib.Path) -> pathlib.Path:
    archive_dir = (tmp_path / "packages/unified/kaprekar_unified"
                   / "archive/data")
    archive_dir.mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    archive = {
        "references": [{"id": "REF-X-2000", "title": "Fonte X",
                        "authors": ["A. Autore"], "year": 2000,
                        "source": "Rivista", "status": "verified"}],
        "theorems": [{
            "id": "THM-TEST-6174", "kind": "theorem",
            "title": "Punto fisso di prova",
            "statement": "Gli stati convergono alla costante 6174.",
            "section": "Prova", "source_ids": ["REF-X-2000"],
            "status": "verified", "proof_status": "direct",
            "tags": ["core"]}],
        "hypotheses": [{
            "id": "HYP-TEST", "kind": "hypothesis",
            "title": "Ipotesi spettrale di prova",
            "statement": "Lo spettro potrebbe essere universale.",
            "section": "Prova", "source_ids": [],
            "status": "speculative", "proof_status": "experimental",
            "tags": []}],
    }
    (archive_dir / "kaprekar_archive_0.3.0.json").write_text(
        json.dumps(archive))
    (tmp_path / "README.md").write_text(
        "# Corpus di prova\n\nTesto introduttivo abbastanza lungo "
        "sulla routine e sugli attrattori del sistema finito.\n")
    (tmp_path / "docs" / "NOTA.md").write_text(
        "# Nota\n\n## Formula\n\nLa mappa $K_B(x)$ ordina le cifre "
        "in ordine decrescente e crescente e calcola la differenza "
        "tra i due numeri ottenuti a larghezza fissa.\n")
    return tmp_path


def test_manifest_and_chunks_epistemic(tmp_path):
    rag = kaprekar_rag.KaprekarRAG(_synthetic_corpus(tmp_path))
    status = rag.status()
    assert status["available"] and status["chunk_count"] >= 4
    assert status["chunks_by_epistemic_status"]["verified"] >= 1
    assert status["chunks_by_epistemic_status"]["speculative"] == 1
    assert status["chunks_by_epistemic_status"][
        "unclassified_document_text"] >= 1
    manifest = rag.manifest
    assert manifest["schema"] == kaprekar_rag.MANIFEST_SCHEMA
    assert all(len(f["sha256"]) == 64 for f in manifest["files"])
    assert any("conversazioni" in e["path"]
               for e in manifest["excluded"])


def test_search_citations_and_status_always(tmp_path):
    rag = kaprekar_rag.KaprekarRAG(_synthetic_corpus(tmp_path))
    out = rag.search("costante 6174 convergono", limit=5)
    top = out["results"][0]
    assert top["chunk_id"] == "THM-TEST-6174"
    assert top["epistemic_status"] == "verified"
    assert top["proof_status"] == "direct"
    assert top["matched_symbols"] == ["6174"]
    assert top["citation"]["sources"][0]["id"] == "REF-X-2000"
    assert top["citation"]["sources"][0]["status"] == "verified"
    for result in out["results"]:
        assert result["epistemic_status"] and result["proof_status"]
        assert result["citation"]["file"] and result["citation"][
            "chunk_id"]
    spec = rag.search("spettro universale", limit=5,
                      epistemic_status="speculative")
    assert [r["chunk_id"] for r in spec["results"]] == ["HYP-TEST"]
    doc = rag.search("formula mappa cifre decrescente", limit=5,
                     kind="document")
    assert doc["results"]
    assert doc["results"][0]["epistemic_status"] == \
        "unclassified_document_text"
    assert doc["results"][0]["citation"]["lines"]


def test_search_validation_and_unavailable(tmp_path):
    rag = kaprekar_rag.KaprekarRAG(_synthetic_corpus(tmp_path))
    with pytest.raises(ValueError):
        rag.search("   ")
    with pytest.raises(ValueError):
        rag.search("6174", limit=99)
    missing = kaprekar_rag.KaprekarRAG(tmp_path / "assente")
    out = missing.search("6174")
    assert out["error"] == "corpus_unavailable"
    assert out["epistemic_status"] == "no_result_produced"


def test_corpus_read_only_and_stem_symbols():
    assert kaprekar_rag.stem("convergenza") == \
        kaprekar_rag.stem("convergono")
    assert kaprekar_rag.stem("cicli") == kaprekar_rag.stem("ciclo")
    symbols = kaprekar_rag.extract_symbols(
        "THM-4DIGIT-6174 mu_1 $K_B(x)$ φ")
    assert "thm-4digit-6174" in symbols and "6174" in symbols
    assert "mu_1" in symbols and "φ" in symbols


def test_real_corpus_gate_recall_at_5():
    rag = kaprekar_rag.KaprekarRAG()
    if not rag.available:
        pytest.skip("corpus Kaprekar assente (CI): gate solo su local-host")
    data = json.loads((ROOT / "evals"
                       / "kaprekar_rag_queries.json").read_text())
    assert len(data["cases"]) == 30
    before = rag.manifest["aggregate_sha256"]
    ev = kaprekar_rag.evaluate(rag, data["cases"],
                               mode="fts5_symbols")
    plain = kaprekar_rag.evaluate(rag, data["cases"],
                                  mode="fts5_plain")
    assert ev["recall_at_k"] >= data["gate_recall_at_5"], ev["details"]
    assert plain["recall_at_k"] >= 0.8  # baseline onesta registrata
    # Corpus intatto dopo le ricerche (read-only dimostrato).
    assert kaprekar_rag.build_manifest(
        rag.root)["aggregate_sha256"] == before


def test_mcp_server_and_cli(tmp_path, monkeypatch):
    corpus = _synthetic_corpus(tmp_path)
    monkeypatch.setenv("FANGBRIDGE_KAPREKAR_CORPUS", str(corpus))
    kaprekar_rag._RAG = None
    try:
        import fangbridge_kaprekar_rag as server

        assert [t[0] for t in server.TOOLS] == [
            "kaprekar_rag_status", "kaprekar_rag_search",
            "kaprekar_rag_manifest"]
        out = server.handler("kaprekar_rag_search",
                             {"query": "costante 6174"})
        assert out["results"][0]["chunk_id"] == "THM-TEST-6174"
        bad = server.handler("kaprekar_rag_search", {"query": ""})
        assert bad["error"] == "invalid_input"
        manifest = server.handler("kaprekar_rag_manifest", {})
        assert manifest["available"]
    finally:
        kaprekar_rag._RAG = None
    cli = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "fang-kaprekar-rag"),
         "status"], capture_output=True, text=True, timeout=30,
        env={"PATH": "/usr/bin:/bin",
             "FANGBRIDGE_KAPREKAR_CORPUS": str(corpus),
             "HOME": str(tmp_path)})
    assert cli.returncode == 0
    assert json.loads(cli.stdout)["schema"] == kaprekar_rag.SCHEMA


def test_no_vector_dependency_and_profile_coherence():
    text = (ROOT / "src/fangbridge/utils/kaprekar_rag.py").read_text()
    assert "import sqlite_vec" not in text and "import numpy" not in text
    profile_path = ROOT / "mcp-profiles" / "matematica.json"
    catalog_path = ROOT / "mcp-catalog.json"
    if profile_path.exists() and catalog_path.exists():
        profile = json.loads(profile_path.read_text())
        entry = profile["servers"]["fangbridge-kaprekar-rag"]
        assert entry["_profile"] == "matematica"
        assert entry["env"] == {}
        catalog = json.loads(catalog_path.read_text())
        cat = catalog["servers"]["fangbridge-kaprekar-rag"]
        assert cat["disabled"] is True
        assert cat["_profile"] == "matematica"
    trigger = (ROOT / "docs" / "TRIGGER-META-ROUTER.md").read_text()
    assert "kaprekar_rag_search" in trigger
    registro = (ROOT / "docs" / "REGISTRO-SCARTI.md").read_text()
    assert "Fase 45" in registro and "sqlite-vec" in registro


def test_manifest_snapshot_committed():
    snap_path = ROOT / "evals" / "kaprekar_rag_manifest.json"
    snap = json.loads(snap_path.read_text())
    assert snap["schema"] == kaprekar_rag.MANIFEST_SCHEMA
    assert snap["file_count"] >= 10 and snap["chunk_count"] >= 100
    digest = hashlib.sha256(
        "".join(f["sha256"] for f in snap["files"]).encode()
    ).hexdigest()
    assert digest == snap["aggregate_sha256"]
