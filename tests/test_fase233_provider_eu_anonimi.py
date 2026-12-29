"""Fase233 Munito/Regolo/Kilo/Pollinations shadow, Horde scartata."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fangbridge.capability_passport import egress_decision, validate_registry
from fangbridge.free_pool import load_config
from fangbridge.provider_onboarding import (
    enqueue_pollinations, maintenance_check, queue_status,
    run_pollinations_night, start_trial, trial_status)
from fangbridge.provider_shadow import PROVIDERS, build_request, status

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 28, 20, 0, tzinfo=timezone.utc)


def test_provider_metadata_and_anonymous_status():
    st = status(names=set())
    assert st["providers"]["munito"]["blocked"]
    assert st["providers"]["munito"]["registration_url"] == "https://console.munito.ai/keys"
    assert st["providers"]["regolo"]["trial_days"] == 30
    assert st["providers"]["kilo"]["anonymous"] is True
    assert st["providers"]["kilo"]["key_present"] is True
    assert st["providers"]["kilo"]["model"] == "recursive/flint-v1.1:free"
    assert st["providers"]["pollinations"]["data_scope"] == "public_publishable"
    assert "horde" not in PROVIDERS
    assert build_request("pollinations", "ciao")["url"].endswith("/openai")
    assert build_request("kilo", "ciao")["url"].endswith("/chat/completions")


def test_free_pool_config_shadow_only():
    cfg = load_config(ROOT / "config/free-pool.toml")
    assert cfg.paid_fallback is False
    assert cfg.providers["munito-free"].api_key_env == "MUNITO_API_KEY"
    assert cfg.providers["regolo-trial"].free is False
    assert cfg.providers["kilo-free-anon"].api_key_env is None
    assert cfg.providers["pollinations-night"].chat_path == "/openai"
    assert cfg.aliases["public-night-slow"] == ("pollinations-night",)


def test_regolo_trial_timer_no_reset_no_auto_paid(tmp_path):
    state = tmp_path / "state.json"
    assert trial_status(now=NOW, state_path=state)["status"] == "not_started"
    assert start_trial(operator_ok=False, key_present=True,
                       now=NOW, state_path=state)["status"] == "blocked"
    assert start_trial(operator_ok=True, key_present=False,
                       now=NOW, state_path=state)["status"] == "blocked"
    started = start_trial(operator_ok=True, key_present=True,
                          now=NOW, state_path=state)
    assert started["status"] == "active" and started["days_remaining"] == 30
    again = start_trial(operator_ok=True, key_present=True,
                        now=NOW + timedelta(days=2), state_path=state)
    assert again["already_started"] is True and again["reset"] is False
    assert again["started_at"] == started["started_at"]
    alert = trial_status(now=NOW + timedelta(days=24), state_path=state)
    assert alert["status"] == "alert" and alert["auto_paid"] is False
    expired = trial_status(now=NOW + timedelta(days=31), state_path=state)
    assert expired["status"] == "expired"
    assert oct(state.stat().st_mode & 0o777) == "0o600"


def test_pollinations_queue_night_pacing_and_guards(tmp_path):
    state = tmp_path / "queue.json"
    empty = run_pollinations_night(
        transport=lambda req: (_ for _ in ()).throw(AssertionError("rete")),
        now=NOW, state_path=state)
    assert empty["status"] == "skipped" and empty["processed"] == 0
    try:
        enqueue_pollinations("dato interno", data_class="internal",
                             now=NOW, state_path=state)
        raise AssertionError("internal accettato")
    except ValueError:
        pass
    enqueue_pollinations("Riassumi un testo pubblico", now=NOW, state_path=state)
    enqueue_pollinations("Traduci una frase pubblica", now=NOW, state_path=state)
    sleeps = []
    calls = []
    def transport(req):
        calls.append(req)
        return {"status": 200, "ok": True, "content": "OK",
                "usage": {"total_tokens": 10}}
    out = run_pollinations_night(transport=transport, max_items=3,
                                 spacing_s=45, now=NOW,
                                 sleep=sleeps.append, state_path=state)
    assert out["processed"] == 2 and out["queue_len"] == 0
    assert sleeps == [45] and len(calls) == 2
    assert queue_status(state_path=state)["results"] == 2
    assert oct(state.stat().st_mode & 0o777) == "0o600"


def test_pollinations_free_limit_stops_without_retry(tmp_path):
    state = tmp_path / "queue.json"
    enqueue_pollinations("Task pubblico lento", now=NOW, state_path=state)
    out = run_pollinations_night(
        transport=lambda req: {"status": 402, "ok": False, "error": "free limit"},
        now=NOW, sleep=lambda s: None, state_path=state)
    assert out["status"] == "stopped" and out["processed"] == 0
    assert out["queue_len"] == 1


def test_maintenance_check_empty_queue_no_network(tmp_path):
    out = maintenance_check(
        transport=lambda req: (_ for _ in ()).throw(AssertionError("rete")),
        now=NOW, state_path=tmp_path / "state.json")
    assert out["regolo_trial"]["status"] == "not_started"
    assert out["pollinations_night"]["status"] == "skipped"


def test_catalog_passport_registry_cohesion():
    catalog = json.loads((ROOT / "config/tool-catalog.json").read_text())
    components = json.loads((ROOT / "config/component-state.json").read_text())
    assert len(catalog["entries"]) == 129
    assert len(components["components"]) == 110
    assert validate_registry(root=ROOT)["ok"] is True
    assert validate_registry(root=ROOT)["passports"] == 32
    assert egress_decision("kilo-provider", "internal", "kilo-gateway")["allowed"] is False
    assert egress_decision("pollinations-night", "secret", "pollinations-classic")["allowed"] is False
    assert "AI Horde: SCARTATA" in (ROOT / "docs/REGISTRO-SCARTI.md").read_text()
    assert "Fase233 provider EU/anonimi" in (ROOT / "docs/COESIONE.md").read_text()
    maintenance = (ROOT / "scripts/fang-manutenzione-daily").read_text()
    assert "provider_onboarding_maintenance" in maintenance
    assert "maintenance_check(max_items=3)" in maintenance
