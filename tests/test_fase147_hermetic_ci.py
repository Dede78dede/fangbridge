"""Fase147 — hermetic CI: fixture MCP sanitizzate, niente skip debole.

I 3 test rossi in CI (119 health hook root, 126 E2E cohesion catalogo,
136 self-model core-lite) dipendevano da file locali gitignored o da
~/.deepseek. Qui si verifica la superficie sostitutiva: risoluzione
root da checkout/env, precedenza locale reale su esempio sanitizzato,
fixture senza command/env/segreti e sincronia nomi/stati coi locali
quando presenti (deployment personale).
"""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.cohesion_check import (  # noqa: E402
    check, resolve_mcp_file, resolve_profiles_dir)
from fangbridge.lazy_integration import runtime_mcp_servers, self_model  # noqa: E402

FORBIDDEN_KEYS = {"command", "args", "env", "url", "token", "api_key",
                  "secret", "password", "authorization"}


def load_health(env):
    spec = importlib.util.spec_from_file_location(
        "health_fase147", ROOT / "hooks" / "health_refresh_hook.py")
    module = importlib.util.module_from_spec(spec)
    with mock.patch.dict(os.environ, env, clear=False):
        if "FANGBRIDGE_ROOT" not in env:
            os.environ.pop("FANGBRIDGE_ROOT", None)
        spec.loader.exec_module(module)
    return module


class Fase147Hermetic(unittest.TestCase):
    def test_health_root_from_checkout_not_home(self):
        with tempfile.TemporaryDirectory() as home:
            h = load_health({"HOME": home})
        self.assertEqual(Path(h.ROOT), ROOT)
        self.assertTrue(Path(h.MCP_DIR).is_dir())

    def test_health_root_env_precedence(self):
        with tempfile.TemporaryDirectory() as td:
            h = load_health({"FANGBRIDGE_ROOT": td})
            self.assertEqual(Path(h.ROOT), Path(td))

    def test_mcp_resolution_example_fallback_and_local_precedence(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ex = root / "config" / "examples"
            (ex / "mcp-profiles").mkdir(parents=True)
            (ex / "mcp.json").write_text('{"servers": {"a": {}}}')
            (ex / "mcp-profiles" / "core-lite.json").write_text(
                '{"servers": {"a": {}}}')
            path, source = resolve_mcp_file(root, "mcp.json")
            self.assertEqual((path, source), (ex / "mcp.json", "example"))
            self.assertEqual(resolve_profiles_dir(root)[1], "example")
            self.assertEqual(runtime_mcp_servers(root), (["a"], "example"))
            (root / "mcp.json").write_text('{"servers": {"b": {}}}')
            (root / "mcp-profiles").mkdir()
            (root / "mcp-profiles" / "core-lite.json").write_text(
                '{"servers": {"b": {}}}')
            self.assertEqual(resolve_mcp_file(root, "mcp.json")[1], "local")
            self.assertEqual(resolve_profiles_dir(root)[1], "local")
            self.assertEqual(runtime_mcp_servers(root), (["b"], "local"))

    def test_examples_sanitized_names_and_status_only(self):
        examples = ROOT / "config" / "examples"
        files = sorted(examples.rglob("*.json"))
        self.assertGreaterEqual(len(files), 13)  # catalogo+mcp+11 profili
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(set(data), {"servers"}, path)
            for name, entry in data["servers"].items():
                self.assertIsInstance(entry, dict, (path, name))
                self.assertFalse(FORBIDDEN_KEYS & set(entry), (path, name))
                self.assertLessEqual(
                    set(entry), {"_status", "enabled", "disabled"},
                    (path, name))  # Fase148

    def test_examples_in_sync_with_local_when_present(self):
        # Deployment personale: drift fixture/locale deve fallire qui,
        # non in CI dove i locali gitignored non esistono.
        local_catalog = ROOT / "mcp-catalog.json"
        if local_catalog.exists():
            local = json.loads(local_catalog.read_text())["servers"]
            example = json.loads(
                (ROOT / "config/examples/mcp-catalog.json")
                .read_text())["servers"]
            self.assertEqual(
                {k: (v.get("_status"), bool(v.get("enabled", False)),
                     bool(v.get("disabled", True)))
                 for k, v in local.items()},
                {k: (v.get("_status"), bool(v.get("enabled", False)),
                     bool(v.get("disabled", True)))
                 for k, v in example.items()})  # Fase148
        local_mcp = ROOT / "mcp.json"
        if local_mcp.exists():
            self.assertEqual(
                sorted(json.loads(local_mcp.read_text())["servers"]),
                sorted(json.loads((ROOT / "config/examples/mcp.json")
                                  .read_text())["servers"]))
        local_profiles = ROOT / "mcp-profiles"
        if local_profiles.is_dir():
            for profile in sorted(local_profiles.glob("*.json")):
                example = (ROOT / "config/examples/mcp-profiles"
                           / profile.name)
                self.assertTrue(example.exists(), profile.name)
                self.assertEqual(
                    sorted(json.loads(profile.read_text())["servers"]),
                    sorted(json.loads(example.read_text())["servers"]),
                    profile.name)

    def test_cohesion_and_self_model_sources_declared(self):
        result = check(ROOT)
        self.assertEqual(result["findings"], [])
        self.assertEqual(set(result["mcp_sources"].values())
                         <= {"local", "example"}, True)
        self.assertEqual(result["runtime_core_lite"],
                         ["Engram", "codebase-memory",
                          "fangbridge-contract"])
        model = self_model(ROOT)
        self.assertEqual(model["runtime_mcp_core_lite"],
                         result["runtime_core_lite"])
        self.assertIn(model["runtime_mcp_source"], {"local", "example"})
        self.assertLess(len(json.dumps(model)), 4500)


if __name__ == "__main__":
    unittest.main()
