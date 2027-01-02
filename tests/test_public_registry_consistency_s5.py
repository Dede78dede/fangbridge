"""Cross-registry checks for public registry identity and declared state.

Public API IDs are unique; source-backed alias relationships remain explicit.
"""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from fangbridge import api_matrix as api_matrix_module
from fangbridge.api_matrix import STATES as API_MATRIX_STATES

ROOT = Path(__file__).resolve().parents[1]
TOOL_STATES = {"live", "opt_in", "shadow", "blocked", "excluded"}


def _load(relative: str) -> dict[str, Any]:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def _duplicate_ids(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_id[row["id"]].append(row)
    return {entry_id: items for entry_id, items in by_id.items()
            if len(items) > 1}


def _public_api_by_url(matrix: dict[str, Any], url: str) -> dict[str, Any]:
    rows = [row for row in matrix["public_apis"]
            if url in row.get("official_links", [])]
    assert len(rows) == 1, f"Expected one public API record for {url}"
    return rows[0]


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


def test_registry_ids_are_unique_across_public_api_records() -> None:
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
    assert not public_duplicates, (
        f"Duplicate public API IDs need source-backed identity resolution: "
        f"{sorted(public_duplicates)}"
    )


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
    assert not mismatches, f"Tool/API matrix state divergence: {sorted(mismatches)}"


def test_fangbridge_contract_is_live_from_core_lite_without_activation_changes(
        monkeypatch) -> None:
    tools = _load("config/tool-catalog.json")["entries"]
    passports = _load("config/capability-passports.json")["passports"]
    saved_matrix = _load("config/api-matrix.json")
    core_lite = _load("config/examples/mcp-profiles/core-lite.json")["servers"]
    mcp_catalog = _load("config/examples/mcp-catalog.json")["servers"]

    assert "fangbridge-contract" in core_lite
    assert mcp_catalog["fangbridge-contract"]["enabled"] is False
    assert mcp_catalog["fangbridge-contract"]["disabled"] is True
    assert next(row for row in tools if row["id"] == "fangbridge-contract")["state"] == "live"
    assert next(row for row in passports
                if row["id"] == "fangbridge-contract")["state"] == "live"
    assert next(row for row in saved_matrix["entries"]
                if row["id"] == "fangbridge-contract")["state"] == "live"

    # Build only from public repository inputs; don't inspect local HOME secrets.
    monkeypatch.setattr(api_matrix_module, "secret_names", lambda _root: [])
    generated = api_matrix_module.build(ROOT)
    assert next(row for row in generated["entries"]
                if row["id"] == "fangbridge-contract")["state"] == "live"


def test_cloudmersive_public_records_keep_distinct_stable_ids_and_urls() -> None:
    matrix = _load("config/api-matrix.json")
    expected = {
        "https://cloudmersive.com/validate-api":
            "public-api-cloudmersive-validate-cloudmersive-com-validate-api",
        "https://cloudmersive.com/phone-number-validation-API":
            "public-api-cloudmersive-validate-cloudmersive-com-phone-number-validation-api",
    }
    rows = [row for row in matrix["public_apis"]
            if row["name"] == "Cloudmersive Validate"]
    actual = {row["official_links"][0]: row["id"] for row in rows}
    assert actual == expected


def test_answerline_docs_record_is_explicit_alias_of_canonical_service() -> None:
    matrix = _load("config/api-matrix.json")
    canonical = _public_api_by_url(matrix, "https://answerline.dev/")
    documentation = _public_api_by_url(matrix, "https://answerline.dev/docs")

    assert canonical["id"] == "public-api-answerline-answerline-dev"
    assert documentation["id"] == "public-api-answerline-answerline-dev-docs"
    assert documentation["alias_of"] == canonical["id"]
    assert "homepage del prodotto" in canonical["identity_note"]
    assert "documentazione API dello stesso servizio" in documentation[
        "identity_note"]
    assert api_matrix_module.validate(matrix) == []


def test_mapbox_docs_hub_and_web_services_api_keep_distinct_ids() -> None:
    matrix = _load("config/api-matrix.json")
    docs_hub = _public_api_by_url(matrix, "https://docs.mapbox.com/")
    web_services = _public_api_by_url(matrix, "https://docs.mapbox.com/api")

    assert docs_hub["id"] == "public-api-mapbox-docs-mapbox-com"
    assert web_services["id"] == "public-api-mapbox-docs-mapbox-com-api"
    assert docs_hub["id"] != web_services["id"]
    assert "alias_of" not in docs_hub and "alias_of" not in web_services
    assert "indice generale Mapbox" in docs_hub["identity_note"]
    assert "catalogo Web Services APIs" in web_services["identity_note"]


def test_public_api_identity_rules_match_generated_public_snapshot(monkeypatch) -> None:
    monkeypatch.setattr(api_matrix_module, "secret_names", lambda _root: [])
    generated = api_matrix_module.build(ROOT)
    saved = _load("config/api-matrix.json")
    expected = {
        "https://answerline.dev/": (
            "public-api-answerline-answerline-dev", None,
            "servizio AnswerLine; homepage del prodotto"),
        "https://answerline.dev/docs": (
            "public-api-answerline-answerline-dev-docs",
            "public-api-answerline-answerline-dev",
            "documentazione API dello stesso servizio AnswerLine"),
        "https://docs.mapbox.com/": (
            "public-api-mapbox-docs-mapbox-com", None,
            "indice generale Mapbox: SDK, guide e riferimenti di più prodotti"),
        "https://docs.mapbox.com/api": (
            "public-api-mapbox-docs-mapbox-com-api", None,
            "catalogo Web Services APIs: Maps, Navigation, Search e Accounts"),
        "https://cloudmersive.com/validate-api": (
            "public-api-cloudmersive-validate-cloudmersive-com-validate-api",
            None, None),
        "https://cloudmersive.com/phone-number-validation-API": (
            "public-api-cloudmersive-validate-cloudmersive-com-"
            "phone-number-validation-api", None, None),
        "https://ckan.multimediagdansk.pl/en": (
            "public-api-city-gda-sk-ckan-multimediagdansk-pl", None, None),
    }
    assert api_matrix_module.validate(generated) == []
    for url, expected_fields in expected.items():
        generated_row = _public_api_by_url(generated, url)
        saved_row = _public_api_by_url(saved, url)
        actual_fields = (generated_row["id"], generated_row.get("alias_of"),
                         generated_row.get("identity_note"))
        saved_fields = (saved_row["id"], saved_row.get("alias_of"),
                        saved_row.get("identity_note"))
        assert actual_fields == saved_fields == expected_fields


def test_matrix_validator_rejects_public_api_id_collisions() -> None:
    matrix = _load("config/api-matrix.json")
    matrix["public_apis"][1]["id"] = matrix["public_apis"][0]["id"]

    assert "ID public API duplicati" in api_matrix_module.validate(matrix)


def test_matrix_validator_rejects_missing_public_api_alias_target() -> None:
    matrix = _load("config/api-matrix.json")
    alias = next(row for row in matrix["public_apis"] if row.get("alias_of"))
    alias["alias_of"] = "missing-public-api-target"

    assert (f"{alias['id']}: alias_of target mancante"
            in api_matrix_module.validate(matrix))


def test_public_api_identity_decisions_are_visible_in_generated_docs() -> None:
    documentation = (ROOT / "docs/262-registro-matrix-api.md").read_text(
        encoding="utf-8")
    assert "## Identità public API" in documentation
    expected = {
        "public-api-answerline-answerline-dev": "https://answerline.dev/",
        "public-api-answerline-answerline-dev-docs":
            "https://answerline.dev/docs",
        "public-api-mapbox-docs-mapbox-com": "https://docs.mapbox.com/",
        "public-api-mapbox-docs-mapbox-com-api": "https://docs.mapbox.com/api",
    }
    for entry_id, url in expected.items():
        assert entry_id in documentation
        assert url in documentation
    assert "alias di `public-api-answerline-answerline-dev`" in documentation
    assert "Web Services APIs" in documentation
    assert "### Collisioni ID public API non risolte\n\nNessuna." in documentation


def test_freelm_remains_blocked_without_versioned_public_ab_evidence() -> None:
    pin = _load("config/p1-pins.json")["freelm"]
    tools = _load("config/tool-catalog.json")["entries"]
    components = _load("config/component-state.json")["components"]
    matrix = _load("config/api-matrix.json")["entries"]

    assert pin["status"] == "blocked"
    assert "A/B" in pin["gate"]
    assert next(row for row in tools if row["id"] == "freelm-pool")["state"] == "blocked"
    assert next(row for row in components
                if row["id"] == "freelm-pool")["state"] == "blocked"
    assert next(row for row in matrix if row["id"] == "freelm-pool")["state"] == "blocked"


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
