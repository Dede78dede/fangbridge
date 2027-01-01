"""Deterministic consistency checks for public project documentation."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
DOCS = ROOT / "docs"
CATALOG = ROOT / "config" / "tool-catalog.json"
COMPONENTS = ROOT / "config" / "component-state.json"
STATUS_DOC = DOCS / "CATALOG-STATUS.md"
ALLOWED_STATES = {"live", "opt_in", "shadow", "blocked", "excluded"}
README_SHADOW_COMPONENT_IDS = {
    "capability-atlas",
    "meta-router",
    "lazy-executor",
    "ram-manager",
}
ARCHITECTURE_COMPONENT_IDS = {
    "core-lite",
    "core-7",
    "capability-atlas",
    "meta-router",
    "metarouter-mcp",
    "lazy-executor",
    "ram-manager",
    "lane-allocator",
    "capability-passport",
    "unified-ledger",
    "footprint-safe",
    "webui",
    "webui-readonly",
    "browser-use-shadow",
    "monty-sandbox",
    "gateway-patterns",
}


def _counts(path: Path, collection: str) -> Counter[str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload[collection]
    assert isinstance(rows, list)
    return Counter(row["state"] for row in rows)


def _documented_count(markdown: str, state: str, column: str) -> int:
    row = re.search(
        rf"^\|\s*`?{re.escape(state)}`?\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|$",
        markdown,
        re.MULTILINE,
    )
    assert row is not None, f"Missing status row: {state}"
    return int(row.group(1 if column == "catalog" else 2))


def _architecture_component_states(markdown: str) -> dict[str, str]:
    section = re.search(
        r"^## Componenti e confini\s*$\n(?P<body>.*?)(?=^## |\Z)",
        markdown,
        re.MULTILINE | re.DOTALL,
    )
    if section is None:
        raise ValueError("Missing architecture component section")

    states: dict[str, str] = {}
    for line in section.group("body").splitlines():
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0] == "ID canonico" or cells[0].startswith("---"):
            continue
        component_id = cells[0].strip("`").strip()
        state = cells[1].strip("`").strip()
        if not component_id or not state:
            raise ValueError(f"Missing component id or state in row: {line}")
        if state not in ALLOWED_STATES:
            raise ValueError(f"Unknown component state {state!r} for {component_id}")
        if component_id in states:
            raise ValueError(f"Duplicate component id: {component_id}")
        states[component_id] = state
    return states


def test_documented_registry_totals_and_state_counts_match_json() -> None:
    markdown = STATUS_DOC.read_text(encoding="utf-8")
    catalog_payload = json.loads(CATALOG.read_text(encoding="utf-8"))
    component_payload = json.loads(COMPONENTS.read_text(encoding="utf-8"))
    catalog_counts = _counts(CATALOG, "entries")
    component_counts = _counts(COMPONENTS, "components")

    total_row = re.search(r"^\|\s*Totale\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|$", markdown, re.MULTILINE)
    assert total_row is not None
    assert int(total_row.group(1)) == len(catalog_payload["entries"])
    assert int(total_row.group(2)) == len(component_payload["components"])

    for state in ("live", "opt_in", "shadow", "blocked", "excluded"):
        assert _documented_count(markdown, state, "catalog") == catalog_counts[state]
        assert _documented_count(markdown, state, "components") == component_counts[state]


def test_readme_shadow_component_claims_match_canonical_registry() -> None:
    readme = README.read_text(encoding="utf-8")
    status = re.search(
        r"The component registry marks\s+(?P<ids>.*?)\s+as\s+`(?P<state>[^`]+)`\.",
        readme,
        re.DOTALL,
    )
    assert status is not None
    documented_ids = set(re.findall(r"`([^`]+)`", status.group("ids")))
    assert documented_ids == README_SHADOW_COMPONENT_IDS
    assert status.group("state") == "shadow"
    normalized_readme = " ".join(readme.split())
    assert "not an active or universally available runtime" in normalized_readme

    payload = json.loads(COMPONENTS.read_text(encoding="utf-8"))
    canonical = {item["id"]: item["state"] for item in payload["components"]}
    for component_id in documented_ids:
        assert canonical[component_id] == "shadow"


def test_readme_quickstart_matches_commands_and_offline_profile_boundaries() -> None:
    readme = README.read_text(encoding="utf-8")
    section = re.search(
        r"^## Quick start\s*$\n(?P<body>.*?)(?=^## |\Z)",
        readme,
        re.MULTILINE | re.DOTALL,
    )
    assert section is not None
    body = section.group("body")
    command_block = re.search(r"```bash\s*\n(?P<commands>.*?)\n```", body, re.DOTALL)
    assert command_block is not None
    commands = command_block.group("commands")
    assert "Requires Python 3.12+" in body
    for command in (
        "python -m pip install -e .",
        "python -m pip install -r requirements-dev.lock",
        "PYTHONPATH=src:mcp-servers:hooks python -m pytest tests/ -q -rxX -p no:cacheprovider",
    ):
        assert command in commands
    assert 'unset FANGBRIDGE_RUN_NETWORK_INTEGRATION FANGBRIDGE_RUN_PROVIDER_INTEGRATION FANG_ENGRAM_BRIDGE_FULL' in commands
    assert 'HOME="$tmp_home"' in commands
    assert "FANGBRIDGE_RUN_NETWORK_INTEGRATION=1" not in commands
    assert "FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1" not in commands
    assert "--ignore" not in commands
    normalized = " ".join(body.split()).lower()
    assert "from the repository root" in normalized
    assert "this runs the complete public test tree" in normalized
    assert "tests requiring local deployment resources skip with an explicit reason" in normalized
    assert "network and provider gateway checks are separated" in normalized
    assert "they are excluded unless their respective" in normalized
    assert "fangbridge_run_network_integration=1" in normalized
    assert "fangbridge_run_provider_integration=1" in normalized
    assert "ci uses curated gate/coverage selections rather than this entire suite" in normalized
    assert "the wheel contains the core `fangbridge` python package" in normalized


def test_documented_markdown_links_resolve_to_files() -> None:
    for doc in (
        README,
        DOCS / "README.md",
        DOCS / "PROJECT.md",
        DOCS / "ARCHITECTURE.md",
        STATUS_DOC,
    ):
        text = doc.read_text(encoding="utf-8")
        for target in re.findall(r"\[[^\]]*\]\(([^)#]+)(?:#[^)]*)?\)", text):
            if "://" in target or target.startswith(("mailto:", "#")):
                continue
            resolved = (doc.parent / target).resolve()
            assert resolved.is_file(), f"Broken local link in {doc.relative_to(ROOT)}: {target}"


def test_registry_and_test_references_exist() -> None:
    for relative in (
        "config/tool-catalog.json",
        "config/component-state.json",
        "tests/test_public_docs_antidrift.py",
        "docs/README.md",
        "docs/PROJECT.md",
        "docs/ARCHITECTURE.md",
        "docs/CATALOG-STATUS.md",
    ):
        assert (ROOT / relative).is_file(), f"Missing referenced file: {relative}"


def test_architecture_component_states_match_canonical_registry() -> None:
    architecture = (DOCS / "ARCHITECTURE.md").read_text(encoding="utf-8")
    assert "## Modello" in architecture
    documented = _architecture_component_states(architecture)
    payload = json.loads(COMPONENTS.read_text(encoding="utf-8"))
    canonical = {item["id"]: item["state"] for item in payload["components"]}

    assert set(documented) == ARCHITECTURE_COMPONENT_IDS
    assert set(documented) <= set(canonical)
    for component_id, state in documented.items():
        assert state in ALLOWED_STATES
        assert canonical[component_id] == state, (
            f"Architecture state drift for {component_id}: "
            f"documented={state}, registry={canonical[component_id]}"
        )


def test_architecture_component_table_rejects_missing_or_unknown_states() -> None:
    prefix = (
        "## Componenti e confini\n"
        "| ID canonico | Stato del componente | Ruolo |\n"
        "|---|---|---|\n"
    )
    with pytest.raises(ValueError, match="Missing component id or state"):
        _architecture_component_states(prefix + "| `core-lite` |  | esempio |\n")
    with pytest.raises(ValueError, match="Unknown component state"):
        _architecture_component_states(prefix + "| `core-lite` | `unknown` | esempio |\n")


def test_architecture_does_not_claim_shadow_capabilities_are_universally_live() -> None:
    architecture = (DOCS / "ARCHITECTURE.md").read_text(encoding="utf-8")
    text = architecture.lower()
    for capability in ("meta-router", "executor", "browseruse", "browser-use", "gateway"):
        for claim in (
            rf"{re.escape(capability)}[^\n.!?]{{0,100}}(?:live|active|attivo|attiva)\s+(?:di\s+default|by\s+default)",
            rf"{re.escape(capability)}[^\n.!?]{{0,100}}(?:universally live|live universale\b|live universal\b)",
        ):
            assert not re.search(claim, text), f"Default/universal live claim for {capability}"
    states = _architecture_component_states(architecture)
    assert states["core-7"] == "opt_in"
    assert states["lazy-executor"] == "shadow"
    assert states["browser-use-shadow"] == "shadow"
    assert "non sono capacità live universali" in text
    assert "non contiene un componente autonomo con id `gateway`" in text


def test_historical_document_is_marked_and_current_readme_labels_old_snapshot() -> None:
    project = (DOCS / "PROJECT.md").read_text(encoding="utf-8")
    readme = (DOCS / "README.md").read_text(encoding="utf-8")
    assert "Documento storico, non rappresentazione dello stato corrente" in project
    assert "storici" in project.lower()
    assert "[Quick start del README principale](../README.md#quick-start)" in project
    assert "Fotografia storica: FangBridge v4.10" in readme
    assert "non rappresentano lo stato corrente verificato" in readme
