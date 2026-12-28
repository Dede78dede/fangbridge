import json, sqlite3, subprocess, sys
from pathlib import Path
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.unified_ledger import UnifiedLedger, dashboard
from fangbridge.capability_passport import refresh_local


def _mk_outcome(state: Path):
    db = sqlite3.connect(state / "outcome-ab.sqlite3")
    db.execute("""CREATE TABLE outcomes(id INTEGER PRIMARY KEY,ts REAL,
      task_hash TEXT,experiment TEXT,variant TEXT,route TEXT,provider TEXT,
      model TEXT,data_class TEXT,cache_miss INTEGER,output_tokens INTEGER,
      latency_ms REAL,quality REAL,verifier TEXT,outcome TEXT,
      critical INTEGER,source TEXT)""")
    rows = [
        (1, 1.0, "h1", "exp", "control", "free_public", "inferway", "m",
         "public", 100, 700, 1000, 0.5, "v", "ok", 0, "t"),
        (2, 2.0, "h1", "exp", "treatment", "free_public", "inferway", "m",
         "public", 300, 200, 500, 1.0, "v", "ok", 0, "t"),
    ]
    db.executemany("INSERT INTO outcomes VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    db.commit(); db.close()


def test_import_idempotent_backup_and_gate_from_unified(tmp_path):
    state = tmp_path / "state"; state.mkdir()
    _mk_outcome(state)
    led = UnifiedLedger(tmp_path / "uni.sqlite3")
    first = led.import_sources(state, backup_dir=tmp_path / "backup")
    second = led.import_sources(state)
    assert first["sources"]["outcome-ab"] == {"imported": 2, "skipped": 0}
    assert second["sources"]["outcome-ab"] == {"imported": 0, "skipped": 2}
    assert first["backup"]["files"] == 1
    assert oct((tmp_path / "uni.sqlite3").stat().st_mode & 0o777) == "0o600"
    pairs = led.pairs("exp")
    assert len(pairs) == 1 and pairs[0]["pairing"] == "task_hash"
    assert pairs[0]["control"]["total_tokens"] == 800
    assert pairs[0]["treatment"]["total_tokens"] == 500
    gate = led.gate("exp", cell="public_evidence_skeleton", root=ROOT)
    assert gate["source"] == "unified-ledger" and gate["pairs"] == 1
    assert gate["eligible"] is False  # min_pairs 10
    led.close()


def test_secret_and_free_internal_rejected_meta_allowlist(tmp_path):
    led = UnifiedLedger(tmp_path / "uni.sqlite3")
    with pytest.raises(ValueError):
        led.record(kind="provider", source="x", source_id="1",
                   data_class="secret")
    with pytest.raises(ValueError):
        led.record(kind="outcome", source="x", source_id="2",
                   route="free_public", data_class="internal")
    assert led.record(kind="lane", source="x", source_id="3",
                      meta={"capability": "atlas", "prompt": "segreto",
                            "api_key": "mai"})
    meta = json.loads(led.db.execute(
        "SELECT meta_json FROM events").fetchone()[0])
    assert meta == {"capability": "atlas"}
    led.close()


def test_dashboard_cells_passports_free_notes(tmp_path):
    out = dashboard(ROOT, ledger_path=tmp_path / "uni.sqlite3")
    assert out["zero_pay"] is True and out["mode"] == "shadow"
    cell = out["cells"]["public_evidence_skeleton"]
    assert cell["eligible"] is True and cell["promoted"] is True
    assert out["passports"]["total"] >= 15
    assert out["passports"]["fresh_complete"] + len(
        out["passports"]["stale_or_incomplete"]) == out["passports"]["total"]
    providers = {n["provider"] for n in out["free_pool_notes"]}
    assert {"inferway-free", "baseten-credits", "malibu-free",
            "manus-task-shadow"} <= providers
    assert any("UNKNOWN" in n["quota"] for n in out["free_pool_notes"])


def test_refresh_local_only_probed_ok_dry_run():
    probe = {"probes": {"git-local": {"ok": True},
                        "codewhale": {"ok": True},
                        "lane-allocator": {"ok": False},
                        "sympy-local": {"ok": True}}}
    out = refresh_local(ROOT, probe, write=False)
    assert out["write"] is False
    assert set(out["refreshed"]) == {"git-local", "codewhale-0.10.5",
                                     "sympy-local"}
    assert "lane-allocator" in out["not_refreshed"]


def test_cli_dashboard_json(tmp_path, monkeypatch):
    r = subprocess.run([sys.executable, str(ROOT / "scripts/fang-ledger"),
                        "dashboard"], capture_output=True, text=True,
                       check=True, timeout=60)
    out = json.loads(r.stdout)
    assert out["schema"] == "fangbridge.ledger-dashboard/1"
