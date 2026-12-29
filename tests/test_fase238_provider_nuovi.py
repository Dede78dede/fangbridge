"""Fase238 provider nuovi shadow PUBLIC pubblicabile."""
import json
from pathlib import Path
from fangbridge.capability_passport import egress_decision, validate_registry
from fangbridge.free_pool import load_config
from fangbridge.provider_shadow import PROVIDERS, build_request, status
ROOT=Path(__file__).resolve().parents[1]
NEW=["blockrun","freeinference","zhipu-bigmodel","merkium","raon","opentyphoon","plugsky","mixlayer","agnes","novai"]
def test_new_providers_shadow_blocked_or_anonymous():
    st=status(names=set())
    for p in NEW:
        assert p in PROVIDERS and PROVIDERS[p]["data_scope"]=="public_publishable"
        assert build_request(p,"ciao")["url"].endswith("/chat/completions")
    assert st["providers"]["blockrun"]["anonymous"] is True
    assert st["providers"]["blockrun"]["key_present"] is True
    for p in NEW[1:]:
        assert st["providers"][p]["blocked"]
        assert st["providers"][p]["registration_url"].startswith("https://")
    assert "opt-out" in PROVIDERS["raon"]["registration"].lower()
    assert "STOP" in PROVIDERS["zhipu-bigmodel"]["registration"]
    assert "2026-12-31" in PROVIDERS["agnes"]["reset"]
def test_free_pool_and_registries():
    cfg=load_config(ROOT/"config/free-pool.toml")
    assert cfg.paid_fallback is False
    for p in NEW:
        assert cfg.providers[p+"-free"].free is True
        assert cfg.providers[p+"-free"].max_data_class=="public"
    assert set(p+"-free" for p in NEW) <= set(cfg.aliases["shadow-public-eval"])
    cat=json.loads((ROOT/"config/tool-catalog.json").read_text())
    comp=json.loads((ROOT/"config/component-state.json").read_text())
    assert len(cat["entries"])==122 and len(comp["components"])==103
    assert validate_registry(root=ROOT)["ok"] is True
    assert validate_registry(root=ROOT)["passports"]==32
    assert egress_decision("freeinference-provider","internal","freeinference-api")["allowed"] is False
    assert egress_decision("blockrun-provider","secret","blockrun-api")["allowed"] is False
    reg=(ROOT/"docs/REGISTRO-SCARTI.md").read_text()
    for name in ("Kado","Logfare","LLM.kiwi","SEA-LION","BeatAPI"):
        assert name in reg
    assert "Fase238" in (ROOT/"docs/COESIONE.md").read_text()
    assert "BlockRun" in (ROOT/"docs/234-provider-free-token-tabella-completa.md").read_text()
