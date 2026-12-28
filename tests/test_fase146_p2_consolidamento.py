"""P2 ridotto fasi0-4: characterization hermetic, niente rete/segreti."""
import asyncio
import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "mcp-servers"))


def test_intent_catalog_package_e_shim_stessa_route():
    from fangbridge.intent_catalog import classify_route, catalog_version
    import intent_catalog as shim
    assert shim.catalog_version() == catalog_version()
    route = classify_route("non email, ma paper arxiv")
    assert "paper" in route["intents"] and "email" not in route["intents"]
    assert route["provenance"] == "fangbridge.intent_catalog:classify_route"


def test_router_package_senza_mcp_servers():
    from fangbridge.core.router import IntentRouter
    out = asyncio.run(IntentRouter().classify("bug codice python"))
    assert out["domain"] == "code" and out["catalog_version"].startswith("sha256:")


def test_paths_precedenza_env_checkout_personale(tmp_path, monkeypatch):
    from fangbridge.paths import fangbridge_root
    assert fangbridge_root({"FANGBRIDGE_ROOT": str(tmp_path)}) == tmp_path
    assert fangbridge_root({}) == ROOT
    monkeypatch.setenv("HOME", str(tmp_path))
    # checkout reale vince sul default personale quando presente
    assert fangbridge_root({}) == ROOT


def test_health_hook_root_configurabile(tmp_path, monkeypatch):
    monkeypatch.setenv("FANGBRIDGE_ROOT", str(tmp_path))
    spec = importlib.util.spec_from_file_location(
        "health_hook_146", ROOT / "hooks" / "health_refresh_hook.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.ROOT == str(tmp_path)
    assert mod.MCP == str(tmp_path / "mcp.json")
    assert mod.config_is_enabled({"disabled": True}) is False
    assert mod.config_is_enabled({}) is True


def test_memory_store_close_idempotente_e_context(tmp_path):
    from fangbridge.core.memory import MemoryStore
    with MemoryStore(str(tmp_path / "memory.db")) as store:
        assert store.conn is not None
    assert store.conn is None
    store.close()  # idempotente


def test_test118_senza_path_personale():
    text = (ROOT / "tests" / "test_fase118_vnext_p0.py").read_text()
    assert "/home/user" not in text
    assert "parents[1]" in text
