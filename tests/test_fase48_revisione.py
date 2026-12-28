"""Fase 48 — revisione finale: registro completo, catalogo coerente,
metriche outcome esplicite, nessuna wiring nuova."""
import json, os, pathlib, subprocess, sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parent.parent
def read(p): return (ROOT / p).read_text()
def test_registro_copre_fasi_32_47_connessioni():
    t = read("docs/REGISTRO-SCARTI.md")
    for fase in [31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48]:
        assert f"Fase {fase}" in t, fase
    assert "Connessioni local-host" in t and "RTK" in t and "Context7" in t
    assert "proactive-outcomes" in t
def test_catalogo_deprecated_disabilitati_e_conteggi():
    # Fase148 hermetic: niente skip, fixture sanitizzata in CI.
    sys.path.insert(0, str(ROOT / "src"))
    from fangbridge.cohesion_check import resolve_mcp_file
    catalog_path, _source = resolve_mcp_file(ROOT, "mcp-catalog.json")
    cat = json.loads(catalog_path.read_text())["servers"]
    assert len(cat) == 121  # +fangbridge-metarouter Fase175
    from collections import Counter
    assert Counter(s["_status"] for s in cat.values()) == {
        "active": 78, "excluded": 31, "experimental": 9, "deprecated": 3}
    for name, s in cat.items():
        if s["_status"] in ("excluded", "experimental", "deprecated"):
            assert s["enabled"] is False and s["disabled"] is True, name
def test_roadmap_trigger_coesione_aggiornati():
    assert "Fase 48" in read("docs/ROADMAP-INTEGRAZIONI-APPROVATE.md")
    trig = read("docs/TRIGGER-META-ROUTER.md")
    assert "connessioni" in trig.lower() and "fang-proactive-outcome" in trig
    assert "Fase 48" in read("docs/COESIONE.md")
    assert "Fase 48" in read("docs/MATRICE-COERENZA.md")
    assert "Fase 48" in read("docs/DECISIONS.md")
    assert (ROOT / "docs/69-fase48-revisione-finale.md").exists()
def test_outcome_script_e_metriche(tmp_path):
    out = tmp_path / "outcomes.jsonl"; props = tmp_path / "props.jsonl"
    props.write_text(json.dumps({"profile":"coding","category":"A","status":"promoted","servers":["fangbridge-diag"]})+"\n")
    env = {**os.environ, "FANG_PROACTIVE_OUTCOMES": str(out),
           "FANG_PROACTIVE_PROPOSALS": str(props)}
    r = subprocess.run([sys.executable, str(ROOT/"scripts/fang-proactive-metrics")],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "outcome 0" in r.stdout and "NON misurabile" in r.stdout
    r = subprocess.run([sys.executable, str(ROOT/"scripts/fang-proactive-outcome"),
                        "--outcome","accepted","--server","fangbridge-diag",
                        "--profile","coding","--category","A","--latency-ms","12"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0
    rec = json.loads(out.read_text().strip())
    assert rec["outcome"] == "accepted" and "prompt" not in rec
    assert oct(out.stat().st_mode)[-3:] == "600"
    r = subprocess.run([sys.executable, str(ROOT/"scripts/fang-proactive-metrics")],
                       capture_output=True, text=True, env=env)
    assert "outcome 1" in r.stdout and "copertura" in r.stdout
def test_nessuna_wiring_nuova():
    # operator 2026-12-24: core-lite 3 default reale, core 7 profilo opt-in.
    sys.path.insert(0, str(ROOT / "src"))
    from fangbridge.cohesion_check import resolve_mcp_file, resolve_profiles_dir
    runtime_path, _ = resolve_mcp_file(ROOT, "mcp.json")
    runtime = json.loads(runtime_path.read_text())["servers"]
    assert len(runtime) == 3
    profiles_dir, _ = resolve_profiles_dir(ROOT)
    core = json.loads((profiles_dir / "core.json").read_text())["servers"]
    assert len(core) == 7
    prof = json.loads((profiles_dir / "sperimentale.json").read_text())
    lst = prof.get("servers", prof) if isinstance(prof, dict) else prof
    assert lst in ([], {})
