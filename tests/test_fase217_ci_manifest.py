import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


def _load_script():
    import importlib.util
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader(
        "fang_ci_manifest",
        SourceFileLoader("fang_ci_manifest",
                         str(ROOT / "scripts/fang-ci-manifest")))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_manifest_check_ok_and_batch1_in_gate():
    mod = _load_script()
    out = mod.check(ROOT)
    assert out["ok"], out["problems"]
    manifest = json.loads((ROOT / "config/ci-test-manifest.json")
                          .read_text(encoding="utf-8"))
    assert manifest["counts"]["total"] == len(manifest["tests"])
    assert manifest["counts"]["in_ci_any"] > 82  # lotto1 oltre baseline212
    for name in mod.BATCH1:
        assert manifest["tests"][name]["in_ci_gate"] is True
        assert manifest["tests"][name]["batch"] == 1
    for name in mod.BATCH2:
        assert manifest["tests"][name]["in_ci_gate"] is True
        assert manifest["tests"][name]["batch"] == 2


def test_removed_xss_selectors_and_gateway_contract_are_not_in_ci_gate():
    mod = _load_script()
    gate, coverage, selectors = mod.ci_lists(ROOT)
    assert selectors == []
    assert "test_e2e_pipeline.py" not in gate
    assert "test_e2e_pipeline.py" not in coverage
    manifest = mod.build_manifest(ROOT)
    e2e_entry = manifest["tests"]["test_e2e_pipeline.py"]
    gateway_entry = manifest["tests"]["test_gateway_offline_contract.py"]
    assert e2e_entry["in_ci_gate"] is False
    assert "ci_gate_selectors" not in e2e_entry
    assert "test_gateway_offline_contract.py" not in gate
    assert "test_gateway_offline_contract.py" not in coverage
    assert gateway_entry["in_ci_gate"] is False


def test_cli_check():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/fang-ci-manifest"),
                        "check"], capture_output=True, text=True,
                       check=True, timeout=60)
    assert json.loads(r.stdout)["ok"] is True
