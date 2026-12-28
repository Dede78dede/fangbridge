"""Fase243: snapshot public-apis quarantena offline, gate per-item."""
import hashlib
import json
import stat
from pathlib import Path

from fangbridge.public_api_catalog import (
    activation_gate, build_index, load_manifest, normalize_url,
    parse_readme, search, verify_snapshot)

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = """# Public APIs
### APILayer APIs
| API | Description | Call |
|:---|:---|:---|
| [Sponsor](https://ipstack.com/?utm_source=x) | sponsored | x |
## MCP Servers
| Name | Description | Auth | Transport | Install |
|:---|:---|:---|:---|:---|
| [McpPromo](https://example.com/mcp) | promo | No | HTTP | x |
## Index
### Animals
API | Description | Auth | HTTPS | CORS |
|:---|:---|:---|:---|:---|
| [Cat Facts](https://catfact.ninja/?utm_source=spam) | Daily cat facts | No | Yes | Yes |
| [Cat Facts dup](https://catfact.ninja) | Daily cat facts | `apiKey` | Yes | Yes |
| [Market](https://rapidapi.com/foo) | marketplace weather | `apiKey` | Yes | Unknown |
### Weather
API | Description | Auth | HTTPS | CORS |
|:---|:---|:---|:---|:---|
| [Open Weather](https://openweathermap.org/api) | Weather forecast data | `apiKey` | Yes | No |
## License
"""


def test_parse_excludes_sponsor_mcp_and_dedups():
    entries, stats = parse_readme(FIXTURE)
    names = [e.name for e in entries]
    assert "Sponsor" not in names and "McpPromo" not in names
    assert stats["rows_excluded_sponsor_mcp"] == 2
    assert stats["entries_unique"] == 3
    assert stats["duplicates_merged"] == 1 and stats["conflicts"] == 1
    cat = next(e for e in entries if e.name == "Cat Facts")
    assert cat.url == "https://catfact.ninja/" and cat.auth == "No"
    assert next(e for e in entries if e.name == "Market").marketplace


def test_normalize_url_strips_tracking():
    assert normalize_url("https://EXAMPLE.com/a/?utm_x=1&b=2#f") == \
        "https://example.com/a?b=2"


def _fixture_root(tmp_path):
    snap = tmp_path / "data/quarantine/public-apis/README.snapshot.md"
    snap.parent.mkdir(parents=True)
    snap.write_text(FIXTURE, encoding="utf-8")
    entries, stats = parse_readme(FIXTURE)
    manifest = {
        "schema": "fangbridge.public-apis-manifest/1",
        "source": "public-apis/public-apis", "source_commit": "abc",
        "source_date": "2026-12-27", "license": "MIT",
        "snapshot_path": "data/quarantine/public-apis/README.snapshot.md",
        "snapshot_sha256": hashlib.sha256(FIXTURE.encode()).hexdigest(),
        "counts": stats, "excluded_sections": ["APILayer APIs", "MCP Servers"],
    }
    cfg = tmp_path / "config/public-apis-manifest.json"
    cfg.parent.mkdir(parents=True)
    cfg.write_text(json.dumps(manifest), encoding="utf-8")
    return tmp_path


def test_index_search_offline_and_perms(tmp_path):
    root = _fixture_root(tmp_path)
    db = tmp_path / "state/index.sqlite3"
    built = build_index(root, db)
    assert built["network_calls"] == 0
    assert stat.S_IMODE(db.stat().st_mode) == 0o600
    found = search("weather forecast", root=root, db_path=db)
    assert found and found[0]["name"] == "Open Weather"
    assert found[0]["activation"] == "gate_operator_per_item"
    free = search("cat", root=root, db_path=db, auth="No", https="Yes")
    assert [r["name"] for r in free] == ["Cat Facts"]
    assert verify_snapshot(root)["ok"]


def test_verify_detects_tamper(tmp_path):
    root = _fixture_root(tmp_path)
    snap = root / "data/quarantine/public-apis/README.snapshot.md"
    snap.write_text(FIXTURE + "tamper", encoding="utf-8")
    assert not verify_snapshot(root)["ok"]


def test_activation_gate_never_activates():
    gate = activation_gate({"name": "X", "url": "https://example.com"})
    assert gate["activated"] is False and gate["requires_operator_gate"]
    assert gate["data_class"] == "PUBLIC only"


def test_module_has_no_network_imports():
    src = (ROOT / "src/fangbridge/public_api_catalog.py").read_text()
    for banned in ("urllib.request", "socket", "requests", "http.client"):
        assert banned not in src


def test_committed_snapshot_matches_manifest():
    manifest = load_manifest(ROOT)
    result = verify_snapshot(ROOT)
    assert result["ok"], result
    assert manifest["license"] == "MIT"
    assert manifest["counts"]["entries_unique"] > 1000
    assert manifest["counts"]["rows_excluded_sponsor_mcp"] > 0
