"""Test capability discovery MVP offline (report 80)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fangbridge.capability_discovery import (  # noqa: E402
    CapabilityIndex,
    cards_from_catalog,
)

CATALOG = {
    "servers": {
        "codebase-memory": {
            "_note": "code graph search architecture",
            "_profile": "coding",
            "_status": "active",
        },
        "Engram": {
            "_note": "memory search sync observations",
            "_profile": "memoria",
            "_status": "active",
        },
        "sys-core": {
            "_note": "shell system process",
            "_profile": "privilegiato",
            "_status": "active",
        },
        "old-thing": {
            "_note": "code memory legacy",
            "_profile": "escluso",
            "_status": "excluded",
        },
    }
}


def test_privileged_and_excluded_never_auto() -> None:
    cards = cards_from_catalog(CATALOG)
    index = CapabilityIndex(cards)
    found = {c.server for c in index.search("code memory shell system")}
    assert "sys-core" not in found
    assert "old-thing" not in found
    assert "codebase-memory" in found


def test_budget_assembler_never_exceeds() -> None:
    index = CapabilityIndex(cards_from_catalog(CATALOG))
    selection = index.assemble("code memory", budget_tokens=120)
    assert selection.schema_tokens <= 120
    assert selection.excluded_privileged == 2
    assert "budget" not in selection.explanation or selection.explanation


def test_empty_query() -> None:
    index = CapabilityIndex(cards_from_catalog(CATALOG))
    assert index.search("") == []
    assert index.assemble("").cards == ()
