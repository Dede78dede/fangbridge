"""Offline smoke test for scripts/fang-lowram-benchmark (Fase55).

No network, no third-party dependencies. Runnable with pytest, or standalone:
    python tests/test_fase55_lowram.py
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
from importlib.machinery import SourceFileLoader

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "fang-lowram-benchmark"


def _load():
    # SCRIPT has no .py extension, so spec_from_file_location yields None;
    # load it explicitly as Python source.
    loader = SourceFileLoader("fang_lowram_bench", str(SCRIPT))
    spec = importlib.util.spec_from_loader("fang_lowram_bench", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_measure_returns_sane_fields():
    module = _load()
    result = module.measure([sys.executable, "-c", "pass"])
    assert result["exit_code"] == 0
    assert result["wall_s"] >= 0.0
    assert result["max_rss_kb"] > 0


def test_availability_flags():
    module = _load()
    avail = module.availability()
    for tool in ("rg", "fd", "jq", "grep", "find"):
        assert avail[tool] is (shutil.which(tool) is not None)


def test_cli_emits_valid_json_offline():
    proc = subprocess.run(
        [sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=str(ROOT)
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["phase"] == "fase55"
    expected_absent = [tool for tool in ("rg", "fd") if shutil.which(tool) is None]
    assert data["tools_absent"] == expected_absent
    results = {entry["tool"]: entry for entry in data["results"]}
    assert set(results) == {"grep", "find", "jq", "python-json", "rg", "fd"}
    for tool in ("grep", "find", "jq", "python-json"):
        assert results[tool]["exit_code"] == 0
        assert results[tool]["wall_s"] >= 0.0
        assert results[tool]["max_rss_kb"] > 0
    for tool in expected_absent:
        assert results[tool]["status"] == "absent"


if __name__ == "__main__":
    import traceback

    failures = 0
    for name in sorted(globals()):
        if name.startswith("test_") and callable(globals()[name]):
            try:
                globals()[name]()
                print(f"PASS {name}")
            except Exception:
                failures += 1
                print(f"FAIL {name}")
                traceback.print_exc()
    raise SystemExit(1 if failures else 0)
