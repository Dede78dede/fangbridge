import json
from runpy import run_path
from pathlib import Path

from fangbridge.api_matrix import REQUIRED, build, render_md, validate

ROOT = Path(__file__).resolve().parents[1]
MATRIX_CLI = run_path(str(ROOT / "scripts/fang-api-matrix"))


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


def test_canonical_entry_ids_are_order_independent():
    canonical_ids = MATRIX_CLI["canonical_entry_ids"]
    entries = [
        {"id": "headroom", "kind": "component"},
        {"id": "freelm-pool", "kind": "component"},
        {"id": "synthetic-secret", "kind": "secret_name"},
    ]
    expected = ["freelm-pool", "headroom"]
    assert canonical_ids(entries) == expected
    assert canonical_ids(list(reversed(entries))) == expected


def test_canonical_ids_ignore_synthetic_home_secret_inventory(tmp_path, monkeypatch):
    home = tmp_path / "home"
    secrets_file = home / ".config" / "fangbridge" / "secrets.env"
    secrets_file.parent.mkdir(parents=True)
    secrets_file.write_text("FANGBRIDGE_MATRIX_SYNTHETIC_TOKEN=dummy-value\n")
    monkeypatch.setenv("HOME", str(home))

    built = build(ROOT)
    built_ids = [entry["id"] for entry in built["entries"]]
    assert "fangbridge-matrix-synthetic-token" in built_ids

    dynamic_kinds = {"secret_name", "env_reference"}
    synthetic_saved = [entry for entry in built["entries"]
                       if entry.get("kind") not in dynamic_kinds]
    synthetic_saved += [
        {"id": "old-local-secret", "kind": "secret_name"},
        {"id": "old-env-reference", "kind": "env_reference"},
    ]
    canonical_ids = MATRIX_CLI["canonical_entry_ids"]
    assert canonical_ids(synthetic_saved) == canonical_ids(built["entries"])

    changed_canonical = [dict(entry) for entry in synthetic_saved]
    changed_canonical[0]["id"] = "unexpected-canonical-id"
    assert canonical_ids(changed_canonical) != canonical_ids(built["entries"])
