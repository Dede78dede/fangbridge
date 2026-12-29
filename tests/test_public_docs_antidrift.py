"""Deterministic consistency checks for public project documentation."""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CATALOG = ROOT / "config" / "tool-catalog.json"
COMPONENTS = ROOT / "config" / "component-state.json"
STATUS_DOC = DOCS / "CATALOG-STATUS.md"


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


def test_documented_markdown_links_resolve_to_files() -> None:
    for doc in (DOCS / "README.md", DOCS / "PROJECT.md", DOCS / "ARCHITECTURE.md", STATUS_DOC):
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


def test_architecture_does_not_claim_shadow_capabilities_are_universally_live() -> None:
    text = (DOCS / "ARCHITECTURE.md").read_text(encoding="utf-8").lower()
    for capability in ("meta-router", "executor", "browseruse", "browser-use"):
        assert not re.search(
            rf"{re.escape(capability)}[^\n.!?]{{0,100}}(?:live universale|universalmente live|always live|universally live)",
            text,
        ), f"Universal live claim for {capability}"
    assert "non sono capacità live universali" in text
    assert "shadow" in text


def test_historical_document_is_marked_and_current_readme_labels_old_snapshot() -> None:
    project = (DOCS / "PROJECT.md").read_text(encoding="utf-8")
    readme = (DOCS / "README.md").read_text(encoding="utf-8")
    assert "Documento storico, non rappresentazione dello stato corrente" in project
    assert "storici" in project.lower()
    assert "Fotografia storica: FangBridge v4.10" in readme
    assert "non rappresentano lo stato corrente verificato" in readme
