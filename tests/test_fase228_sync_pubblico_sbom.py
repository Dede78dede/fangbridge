"""Fase228: SBOM completo, attribuzione htmx 0BSD, licenze sync pubblico."""
import hashlib
import importlib.util
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _gen():
    spec = importlib.util.spec_from_file_location(
        "generate_sbom", ROOT / "scripts" / "generate_sbom.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sbom_completo_superfici():
    sbom = json.loads((ROOT / "sbom.json").read_text(encoding="utf-8"))
    comps = sbom["components"]
    assert len(comps) >= 90
    by_name = {}
    for comp in comps:
        by_name.setdefault(comp["name"].lower(), []).append(comp)
    # Runtime vuoto dichiarato, unico required = vendored htmx.
    required = [c["name"] for c in comps if c.get("scope") == "required"]
    assert required == ["htmx"]
    # Dev lock, extras, Rust, CI, toolchain presenti.
    for name in ("pytest", "python-telegram-bot", "marimo", "ortools",
                 "serde_json", "checkout", "setup-python", "lean4-toolchain"):
        assert name in by_name, name
    # Nessun duplicato PyPI omonimo.
    pypi = [c["name"].lower() for c in comps
            if c.get("purl", "").startswith("pkg:pypi/")]
    assert len(pypi) == len(set(pypi))
    # Deterministico: rigenerazione identica.
    assert (ROOT / "sbom.json").read_bytes() == _gen().render_sbom()


def test_htmx_attribuito_0bsd():
    sbom = json.loads((ROOT / "sbom.json").read_text(encoding="utf-8"))
    htmx = next(c for c in sbom["components"] if c["name"] == "htmx")
    assert htmx["version"] == "1.9.12"
    assert htmx["licenses"] == [{"license": {"id": "0BSD"}}]
    raw = (ROOT / "src/fangbridge/webui/static/htmx.min.js").read_bytes()
    assert htmx["hashes"][0]["content"] == hashlib.sha256(raw).hexdigest()
    notices = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    assert "htmx 1.9.12" in notices and "Zero-Clause BSD (0BSD)" in notices
    assert "does not vendor" not in notices
    assert "LGPL-3.0" in notices  # extra telegram dichiarato


def test_packaging_licenze_viaggiano():
    manifest = (ROOT / "MANIFEST.in").read_text(encoding="utf-8")
    assert "THIRD_PARTY_NOTICES.md" in manifest and "sbom.json" in manifest
    cargo = (ROOT / "rust-dbus-bridge/Cargo.toml").read_text(encoding="utf-8")
    assert "license =" in cargo
