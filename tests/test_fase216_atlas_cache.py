import json, os, stat, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.capability_atlas import (atlas_sources_fingerprint,
                                         build_atlas, load_or_build_atlas,
                                         search_cards)
from fangbridge.lane_allocator import load_config


def _skill(tmp_path, body="skill prova atlas cache"):
    d = tmp_path / "skills" / "prova"
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(
        f"---\nname: prova\ndescription: {body}\n---\n{body}\n",
        encoding="utf-8")
    return tmp_path / "skills"


def test_cache_miss_hit_invalidate_corrupt(tmp_path):
    skills = _skill(tmp_path)
    cache = tmp_path / "state" / "atlas-cache.json"
    atlas1, meta1 = load_or_build_atlas(
        ROOT, skill_roots=[skills], cache_path=cache)
    assert meta1["cache"] == "miss" and meta1["sources"] > 10
    assert atlas1["slim_search_cache"] is True
    assert stat.S_IMODE(cache.stat().st_mode) == 0o600
    assert stat.S_IMODE(cache.parent.stat().st_mode) == 0o700
    atlas2, meta2 = load_or_build_atlas(
        ROOT, skill_roots=[skills], cache_path=cache)
    assert meta2["cache"] == "hit"
    assert meta2["fingerprint"] == meta1["fingerprint"]
    assert atlas2["counts"] == atlas1["counts"]
    # edit skill (size cambia) invalida fingerprint mtime/size
    _skill(tmp_path, body="skill prova atlas cache modificata piu lunga")
    _atlas3, meta3 = load_or_build_atlas(
        ROOT, skill_roots=[skills], cache_path=cache)
    assert meta3["cache"] == "miss"
    assert meta3["fingerprint"] != meta1["fingerprint"]
    cache.write_text("{corrupt", encoding="utf-8")
    _atlas4, meta4 = load_or_build_atlas(
        ROOT, skill_roots=[skills], cache_path=cache)
    assert meta4["cache"] == "corrupt_rebuilt"
    _atlas5, meta5 = load_or_build_atlas(
        ROOT, skill_roots=[skills], cache_path=cache, use_cache=False)
    assert meta5["cache"] == "disabled"


def test_slim_search_matches_full_top_ids(tmp_path):
    skills = _skill(tmp_path)
    slim, _meta = load_or_build_atlas(
        ROOT, skill_roots=[skills], cache_path=tmp_path / "c.json")
    full = build_atlas(ROOT, skill_roots=[skills])
    for query in ("serena codice semantico", "kokoro tts voce",
                  "baseten model apis"):
        assert [c["id"] for c in search_cards(slim, query)["cards"]] == \
            [c["id"] for c in search_cards(full, query)["cards"]]
        assert all("_hay" not in c
                   for c in search_cards(slim, query)["cards"])


def test_fingerprint_stable_and_cell_promoted_exception_fase219():
    fp1, n1 = atlas_sources_fingerprint(ROOT, include_skills=False)
    fp2, n2 = atlas_sources_fingerprint(ROOT, include_skills=False)
    assert fp1 == fp2 and n1 == n2 > 10
    cfg = load_config(ROOT)
    cell = cfg["promotion_cells"]["internal_complex_discovery"]
    assert cell["promoted"] is True and cell["promoted_by"] == "operator"
    assert cell["eligible"] is False  # latenza relativa FAIL fase216d
    assert cfg["mode"] == "shadow" and cfg["zero_pay"] is True
