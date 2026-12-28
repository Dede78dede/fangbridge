"""Fase149 DSH shadow governance: PUBLIC only, forbidden, catalogo."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.dsh_shadow import admission, load_config
from fangbridge.lazy_integration import autonomy_class, capability_card, partition
from fangbridge.outcome_ab import OutcomeLedger

SNAP = {"total_mb": 3420, "available_mb": 1899, "swap_used_mb": 455,
        "psi_memory": {"some_avg10": 0.0, "full_avg10": 0.0}, "load1": 0.5}


class TestDshShadow(unittest.TestCase):
    def test_config_public_shadow(self):
        cfg = load_config()
        self.assertEqual(cfg["state"], "shadow")
        self.assertEqual(cfg["data_classes"], ["public"])
        self.assertIn("external-consent", cfg["forbidden"])

    def test_admission_public_admit_internal_secret_deny(self):
        self.assertEqual(admission("public", snap=SNAP)["decision"], "admit")
        for dc in ("internal", "secret"):
            adm = admission(dc, snap=SNAP)
            self.assertEqual(adm["decision"], "deny", dc)

    def test_forbidden_actions_and_cost_cap(self):
        for act in ("external-consent", "install-bundle", "plugin-import",
                    "bridge-community", "serve-acp", "full-access"):
            self.assertEqual(
                admission("public", action=act, snap=SNAP)["decision"],
                "deny", act)
        self.assertEqual(
            admission("public", est_cost_usd=1.0, snap=SNAP)["decision"],
            "deny")

    def test_catalog_entries_levels_classes(self):
        cat = json.loads((ROOT / "config/tool-catalog.json").read_text())
        by_id = {e["id"]: e for e in cat["entries"]}
        launcher = by_id["dsh-launcher-headless"]
        acp = by_id["dsh-agent-acp"]
        self.assertEqual(capability_card(launcher)["level"], "L3")
        self.assertEqual(autonomy_class(launcher), "C")
        self.assertEqual(capability_card(acp)["level"], "L2")
        self.assertEqual(autonomy_class(acp), "B")
        self.assertEqual(launcher["data_classes"], ["public"])
        part = partition()
        self.assertTrue(part["sum_ok"])
        self.assertEqual(sum(part["counts"].values()),
                         part["catalog_entries"])

    def test_component_shadow(self):
        st = json.loads((ROOT / "config/component-state.json").read_text())
        comp = {c["id"]: c for c in st["components"]}["dsh-harness"]
        self.assertEqual(comp["state"], "shadow")
        self.assertTrue((ROOT / comp["doc"]).exists())

    def test_outcome_route_public_only(self):
        with tempfile.TemporaryDirectory() as td:
            led = OutcomeLedger(Path(td) / "o.sqlite3")
            led.record(task="t", route="dsh_shadow", outcome="ok",
                       data_class="public")
            with self.assertRaises(ValueError):
                led.record(task="t", route="dsh_shadow", outcome="ok",
                           data_class="internal")
            led.close()


if __name__ == "__main__":
    unittest.main()
