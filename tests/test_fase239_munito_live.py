"""Fase239 Munito chiave installata, eval live shadow PUBLIC."""
import json
from pathlib import Path
from fangbridge.capability_passport import egress_decision, validate_registry
from fangbridge.free_pool import load_config
from fangbridge.provider_shadow import PROVIDERS, status
ROOT = Path(__file__).resolve().parents[1]

def test_munito_key_present_shadow_public():
    st = status(names={"MUNITO_API_KEY"})
    assert st["providers"]["munito"]["key_present"] is True
    assert st["providers"]["munito"]["blocked"] is None
    assert PROVIDERS["munito"]["data_scope"] == "public"
    cfg = load_config(ROOT / "config/free-pool.toml")
    assert cfg.paid_fallback is False
    assert cfg.providers["munito-free"].free is True
    assert cfg.providers["munito-free"].max_data_class == "public"
    assert "munito-free" in cfg.aliases["shadow-public-eval"]

def test_munito_registries_measured():
    cat = json.loads((ROOT / "config/tool-catalog.json").read_text())
    comp = json.loads((ROOT / "config/component-state.json").read_text())
    assert len(cat["entries"]) == 129 and len(comp["components"]) == 110
    assert validate_registry(root=ROOT)["ok"] is True
    assert validate_registry(root=ROOT)["passports"] == 32
    pas = json.loads((ROOT / "config/capability-passports.json").read_text())
    mun = [p for p in pas["passports"] if p["id"] == "munito-provider"][0]
    assert mun["state"] == "shadow"
    assert mun["epistemic"]["status"] == "measured"
    assert "key_absent_registration_operator" not in mun["negative"]
    assert egress_decision("munito-provider", "internal", "munito-eu-api")["allowed"] is False
    assert egress_decision("munito-provider", "secret", "munito-eu-api")["allowed"] is False
    doc = (ROOT / "docs/239-munito-eval-live-shadow.md").read_text()
    assert "3/4" in doc and "753" in doc
    assert "Fase239" in (ROOT / "docs/COESIONE.md").read_text()
    tab = (ROOT / "docs/234-provider-free-token-tabella-completa.md").read_text()
    assert "Munito AI (FR/EU) | shadow, chiave installata" in tab
