"""Fase 40: ADR leggeri, Sphinx build-check, SBOM/provenance L1.

Stdlib-only: niente sphinx/cyclonedx richiesti (build reale verificata
su local-host e in CI con -W; qui coerenza strutturale che la rende possibile).
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
ADR_DIR = ROOT / "docs" / "adr"


def _adr_files() -> list[pathlib.Path]:
    return sorted(ADR_DIR.glob("[0-9][0-9][0-9][0-9]-*.md"))


def test_adr_numerati_unici_e_indice_coerente():
    files = _adr_files()
    numbers = [f.name[:4] for f in files]
    assert numbers == sorted(set(numbers)), numbers
    assert numbers[0] == "0005"  # continuita' legacy 0001-0004
    index = (ADR_DIR / "README.md").read_text(encoding="utf-8")
    for f in files:
        assert f.name in index, f.name
        text = f.read_text(encoding="utf-8")
        for field in ("- Stato:", "- Data:", "## Contesto", "## Decisione",
                      "## Conseguenze", "## Conferma / riapertura"):
            assert field in text, (f.name, field)
    assert (ADR_DIR / "template.md").exists()


def test_adr_decisioni_d1_d2_d3_e_non_fare():
    joined = "\n".join(f.read_text(encoding="utf-8") for f in _adr_files())
    for needle in ("pulseengine", "fuori dal repo", "edges(subject",
                   "RainEngine rinviato", "ono-sendai", "FIPS",
                   "sigstore", "Rekor", "migrazione Rust"):
        assert needle in joined, needle


def test_sphinx_sorgente_unica_e_toctree_validi():
    assert (ROOT / "docs" / "source" / "conf.py").exists()
    assert not (ROOT / "docs" / "conf.py").exists()  # duplicata stale rimossa
    assert not (ROOT / "docs" / "index.md").exists()
    source = ROOT / "docs" / "source"
    for md in source.rglob("*.md"):
        text = md.read_text(encoding="utf-8")
        for block in re.findall(r"```\{toctree\}(.*?)```", text, re.S):
            for line in block.splitlines():
                entry = line.strip()
                if not entry or entry.startswith(":"):
                    continue
                target = (md.parent / entry).with_suffix(".md")
                assert target.exists(), (md, entry)
    conf = (source / "conf.py").read_text(encoding="utf-8")
    assert "sys.path" in conf and "myst_parser" in conf
    req = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "sphinx==" in req and "myst-parser==" in req
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "sphinx -W" in ci and "generate_sbom.py --check" in ci
    assert "docs/_build/" in (ROOT / ".gitignore").read_text(encoding="utf-8")


def _load_generator():
    spec = importlib.util.spec_from_file_location(
        "generate_sbom", ROOT / "scripts" / "generate_sbom.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_sbom_deterministico_da_lock():
    gen = _load_generator()
    sbom = json.loads((ROOT / "sbom.json").read_text(encoding="utf-8"))
    assert sbom["bomFormat"] == "CycloneDX"
    assert sbom["metadata"]["component"]["name"] == "fangbridge"
    lock_pins = dict(re.findall(r"^([A-Za-z0-9_.-]+)==([^\\\s]+)",
                                (ROOT / "requirements.lock").read_text(encoding="utf-8"),
                                re.M))
    # Fase228: SBOM completo; runtime required (escluso vendored htmx)
    # resta esattamente requirements.lock (vuoto, stdlib-only).
    runtime = {c["name"]: c["version"] for c in sbom["components"]
               if c.get("scope") == "required" and c["name"] != "htmx"}
    assert runtime == lock_pins
    assert len(sbom["components"]) >= 90
    assert (ROOT / "sbom.json").read_bytes() == gen.render_sbom()
    assert not (ROOT / "reports" / "sbom.json").exists()  # stale maggio rimosso
    script = (ROOT / "scripts" / "generate_sbom.py").read_text(encoding="utf-8")
    wrapper = (ROOT / "scripts" / "generate_sbom.sh").read_text(encoding="utf-8")
    assert "pip install" not in script and "pip install" not in wrapper


def test_provenance_l1_hash_coerenti_niente_sigstore():
    prov = json.loads((ROOT / "docs" / "provenance-l1.json").read_text(encoding="utf-8"))
    assert prov["predicateType"] == "https://slsa.dev/provenance/v1"
    subject = prov["subject"][0]
    assert subject["name"] == "sbom.json"
    digest = hashlib.sha256((ROOT / "sbom.json").read_bytes()).hexdigest()
    assert subject["digest"]["sha256"] == digest
    params = prov["predicate"]["buildDefinition"]["externalParameters"]
    assert re.fullmatch(r"[0-9a-f]{40}", params["git_commit"])
    assert "L1" in params["level"]
    deps = {d["uri"]: d["digest"]["sha256"]
            for d in prov["predicate"]["buildDefinition"]["resolvedDependencies"]}
    for uri in ("requirements.lock", "pyproject.toml"):
        assert deps[uri] == hashlib.sha256((ROOT / uri).read_bytes()).hexdigest()
    sbom_md = (ROOT / "docs" / "sbom.md").read_text(encoding="utf-8")
    assert "SLSA Level 2" not in sbom_md.replace(
        'dichiarazioni "SLSA Level 2"', "")
    assert "Rekor" in sbom_md  # divieto dichiarato, non firma
