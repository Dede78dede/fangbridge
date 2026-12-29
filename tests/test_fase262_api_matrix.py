import json
from pathlib import Path

from fangbridge.api_matrix import REQUIRED, build, render_md, validate

ROOT = Path(__file__).resolve().parents[1]


def test_matrix_complete_reconciled_and_no_secret_values():
    matrix = build(ROOT)
    assert validate(matrix) == []
    inv = matrix["inventory_reconciliation"]
    assert inv["components"] == len(json.loads(
        (ROOT / "config/component-state.json").read_text())["components"])
    assert inv["tool_catalog"] == len(json.loads(
        (ROOT / "config/tool-catalog.json").read_text())["entries"])
    assert inv["mcp_servers"] == len(json.loads(
        (ROOT / "config/examples/mcp-catalog.json").read_text())["servers"])
    assert inv["passports"] == len(json.loads(
        (ROOT / "config/capability-passports.json").read_text())["passports"])
    assert inv["public_apis"]["entries_unique"] == len(matrix["public_apis"])
    assert inv["total_entries_including_public_apis"] == \
        len(matrix["entries"]) + len(matrix["public_apis"])
    ids = {e["id"] for e in matrix["entries"]}
    assert {"kaggle", "kaggle-gpu-kernel", "freebuff", "deepseek-v4-pro-codewhale"} <= ids
    kaggle = next(e for e in matrix["entries"] if e["id"] == "kaggle")
    assert kaggle["kind"] == "gpu"
    assert kaggle["key"]["env_names"] == ["KAGGLE_API_TOKEN"]
    assert kaggle["owner"] == "operator"
    freebuff = next(e for e in matrix["entries"] if e["id"] == "freebuff")
    assert freebuff["state"] == "discarded" and freebuff["discard_reason"]
    for entry in matrix["entries"] + matrix["public_apis"]:
        assert all(field in entry for field in REQUIRED)


def test_matrix_saved_and_md_generated():
    saved = json.loads((ROOT / "config/api-matrix.json").read_text())
    assert validate(saved) == []
    md = (ROOT / "docs/262-registro-matrix-api.md").read_text()
    assert md == render_md(saved)
    for heading in ("Vista gerarchica per stato", "Vista gerarchica per tipo",
                    "Vista gerarchica per rischio",
                    "Vista gerarchica per classe dati",
                    "Public APIs quarantena"):
        assert heading in md
