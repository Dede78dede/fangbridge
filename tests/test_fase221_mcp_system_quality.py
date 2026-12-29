import json, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def test_quality_baseline_system_recorded():
    data = json.loads((ROOT / "config/mcp-risk-map.json").read_text())
    base = data["quality_baseline_system"]
    system = [n for n, e in data["modules"].items() if e["risk"] == "system"]
    assert base["modules"] == len(system) == 27
    assert base["ruff_E722"] == 41 and base["ruff_S602"] == 37  # Fase253 Batch B ratchet abbassato
    assert base["mypy_errors"] == 166  # Fase254 Batch C android
    assert base["mypy_files_with_errors"] == 15
    ci = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "fang-mcp-risk-map check --ruff --quality" in ci

def test_quality_check_ratchet_live():
    r = subprocess.run([sys.executable, str(ROOT / "scripts/fang-mcp-risk-map"),
                        "check", "--quality"], capture_output=True,
                       text=True, timeout=300)
    out = json.loads(r.stdout)
    assert out["ok"] is True, out["problems"]
    q = out["quality_system"]
    assert q["modules"] == 27
    assert q["ruff_E722"] <= 41 and q["ruff_S602"] <= 37
    assert q["mypy_errors"] <= 166
