"""Cross-registry consistency checks for the public S5 registry sprint.

The JSON registries are read-only in this sprint. Existing, separately
reported baseline exceptions are allowlisted narrowly so new drift fails CI.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from fangbridge.api_matrix import STATES as API_MATRIX_STATES

ROOT = Path(__file__).resolve().parents[1]
TOOL_STATES = {"live", "opt_in", "shadow", "blocked", "excluded"}
KNOWN_PUBLIC_API_ID_COLLISIONS = {
    "public-api-answerline-answerline-dev",
    "public-api-cloudmersive-validate-cloudmersive-com",
    "public-api-mapbox-docs-mapbox-com",
}
KNOWN_TOOL_MATRIX_STATE_MISMATCHES = {"fangbridge-contract"}


def _load(relative: str) -> dict[str, Any]:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def _duplicate_ids(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_id[row["id"]].append(row)
    return {entry_id: items for entry_id, items in by_id.items()
            if len(items) > 1}


def _path_refs(rows: list[dict[str, Any]]) -> list[str]:
    refs: list[str] = []
    for row in rows:
        for field in ("doc", "docs", "catalog_refs", "sources"):
            value = row.get(field, [])
            values = value if isinstance(value, list) else [value]
            refs.extend(
                item for item in values
                if isinstance(item, str)
                and item.startswith(("docs/", "config/", "data/", "tests/", "scripts/"))
            )
    return refs


def _valid_schema_tokens(value: object) -> bool:
    return value is None or (type(value) is int and value >= 0)


def test_registry_ids_are_unique_except_triaged_quarantine_collisions() -> None:
    tools = _load("config/tool-catalog.json")["entries"]
    components = _load("config/component-state.json")["components"]
    matrix = _load("config/api-matrix.json")

    for label, rows in (
        ("tool catalog", tools),
        ("component state", components),
        ("api matrix entries", matrix["entries"]),
    ):
        duplicates = _duplicate_ids(rows)
        assert not duplicates, f"Duplicate IDs in {label}: {sorted(duplicates)}"

    public_duplicates = _duplicate_ids(matrix["public_apis"])
    assert set(public_duplicates) <= KNOWN_PUBLIC_API_ID_COLLISIONS
    for entry_id, rows in public_duplicates.items():
        assert len(rows) == 2, f"Unexpected multiplicity for {entry_id}"
        urls = {url for row in rows for url in row.get("official_links", [])}
        assert len(urls) == len(rows), f"Duplicate source URL for {entry_id}"


def test_local_document_and_manifest_file_references_exist() -> None:
    tools = _load("config/tool-catalog.json")["entries"]
    components = _load("config/component-state.json")["components"]
    matrix = _load("config/api-matrix.json")
    manifest = _load("config/public-apis-manifest.json")

    refs = _path_refs(tools + components + matrix["entries"] + matrix["public_apis"])
    refs.extend((manifest["snapshot_path"], manifest["license_path"]))
    missing = sorted({ref for ref in refs if not (ROOT / ref).is_file()})
    assert not missing, f"Missing local registry references: {missing}"


def test_registry_states_follow_each_registry_vocabulary() -> None:
    tools = _load("config/tool-catalog.json")["entries"]
    components = _load("config/component-state.json")["components"]
    matrix = _load("config/api-matrix.json")

    for label, rows, allowed in (
        ("tool catalog", tools, TOOL_STATES),
        ("component state", components, TOOL_STATES),
        ("api matrix entries", matrix["entries"], API_MATRIX_STATES),
        ("api matrix public APIs", matrix["public_apis"], API_MATRIX_STATES),
    ):
        invalid = sorted({row.get("state") for row in rows} - allowed)
        assert not invalid, f"States outside {label} vocabulary: {invalid}"

    tool_by_id = {row["id"]: row for row in tools}
    component_by_id = {row["id"]: row for row in components}
    matrix_by_id = {row["id"]: row for row in matrix["entries"]}

    shared_components = set(component_by_id) & set(tool_by_id)
    for entry_id in shared_components:
        assert component_by_id[entry_id]["state"] == tool_by_id[entry_id]["state"]
    for entry_id in set(component_by_id) & set(matrix_by_id):
        if matrix_by_id[entry_id]["kind"] == "component":
            assert component_by_id[entry_id]["state"] == matrix_by_id[entry_id]["state"]

    mismatches = {
        entry_id for entry_id in set(tool_by_id) & set(matrix_by_id)
        if tool_by_id[entry_id]["state"] != matrix_by_id[entry_id]["state"]
    }
    assert mismatches <= KNOWN_TOOL_MATRIX_STATE_MISMATCHES


def test_blocked_rows_have_declared_gates() -> None:
    tools = _load("config/tool-catalog.json")["entries"]
    components = _load("config/component-state.json")["components"]
    matrix = _load("config/api-matrix.json")["entries"]

    for label, rows in (("tool catalog", tools), ("api matrix", matrix)):
        for row in rows:
            if row["state"] == "blocked":
                assert isinstance(row.get("gate"), str) and row["gate"].strip(), (
                    f"Blocked {label} entry lacks gate: {row['id']}"
                )

    gate_rows = tools + matrix
    for component in components:
        if component["state"] != "blocked":
            continue
        supporting = [row for row in gate_rows
                      if row["id"] == component["id"] and row["state"] == "blocked"]
        assert supporting, f"Blocked component lacks a gate-bearing registry row: {component['id']}"
        assert any(isinstance(row.get("gate"), str) and row["gate"].strip()
                   for row in supporting), (
            f"Blocked component lacks a declared gate: {component['id']}"
        )


def test_public_api_manifest_counts_reconcile_with_matrix() -> None:
    manifest = _load("config/public-apis-manifest.json")
    matrix = _load("config/api-matrix.json")
    counts = manifest["counts"]

    assert len(matrix["public_apis"]) == counts["entries_unique"]
    assert matrix["inventory_reconciliation"]["public_apis"] == counts
    assert matrix["inventory_reconciliation"]["public_apis_manifest"] == counts


def test_schema_tokens_preserve_null_zero_and_missing_as_distinct_values() -> None:
    tools = _load("config/tool-catalog.json")["entries"]
    matrix = _load("config/api-matrix.json")["entries"]
    tool_by_id = {row["id"]: row for row in tools}
    matrix_by_id = {row["id"]: row for row in matrix}

    for row in tools:
        assert "schema_tokens" in row, f"Missing schema_tokens field: {row['id']}"
        assert _valid_schema_tokens(row["schema_tokens"]), (
            f"Invalid schema_tokens value for {row['id']}: {row['schema_tokens']!r}"
        )
    assert _valid_schema_tokens(None)
    assert _valid_schema_tokens(0)
    assert not _valid_schema_tokens(False)

    for entry_id in set(tool_by_id) & set(matrix_by_id):
        caps = matrix_by_id[entry_id].get("caps", {})
        assert isinstance(caps, dict)
        if "schema_tokens" in caps:
            catalog_value = tool_by_id[entry_id]["schema_tokens"]
            matrix_value = caps["schema_tokens"]
            assert _valid_schema_tokens(matrix_value)
            assert type(matrix_value) is type(catalog_value)
            assert matrix_value == catalog_value
