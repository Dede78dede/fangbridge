"""Fasi224-226 governance superficie KPI docs vivi."""
from pathlib import Path

from fangbridge.governance import docs_index, kpi, link_check, surface

ROOT = Path(__file__).resolve().parents[1]


def test_surface_tiers_cover_catalog():
    out = surface(ROOT)
    total = sum(out["counts"].values())
    assert total >= 90
    assert out["counts"]["resident_daily"] >= 3
    assert "processo residente" in out["one_in_one_out_scope"]


def test_kpi_decisional():
    out = kpi(ROOT)
    assert out["ci_manifest_counts"]["total"] >= 350
    assert out["decisions_required"]
    assert "safe_mode_drill_s" in out["footprint_baseline"]


def test_living_docs_and_links():
    idx = docs_index(ROOT)
    assert all(idx["living_docs"].values()), idx["living_docs"]
    assert idx["phase_docs_count"] > 100
    assert link_check(ROOT)["ok"] is True
