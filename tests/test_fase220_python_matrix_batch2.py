import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

def test_python_matrix_honest():
    py = (ROOT / "pyproject.toml").read_text()
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert 'requires-python = ">=3.12"' in py
    for v in ("3.12", "3.13", "3.14"):
        assert f"Programming Language :: Python :: {v}" in py
        assert f'"{v}"' in ci
    assert "Programming Language :: Python :: 3.11" not in py
    assert 'target-version = "py312"' in py

def test_batch2_in_gate_manifest():
    import importlib.util
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader(
        "fang_ci_manifest",
        SourceFileLoader("fang_ci_manifest", str(ROOT / "scripts/fang-ci-manifest")))
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert mod.check(ROOT)["ok"]
    manifest = json.loads((ROOT / "config/ci-test-manifest.json").read_text())
    assert manifest["batch2_critical"] == mod.BATCH2
    assert len(mod.BATCH2) == 14
    for name in mod.BATCH2:
        assert manifest["tests"][name]["in_ci_gate"] is True
        assert manifest["tests"][name]["batch"] == 2
        text = (ROOT / "tests" / name).read_text()
        assert "~/.deepseek" not in text  # hermetico
