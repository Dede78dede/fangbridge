import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.cohesion_check import STATES, check


class TestFase76(unittest.TestCase):
    def test_no_drift(self):
        result = check(ROOT)
        self.assertEqual(result["findings"], [])
        self.assertTrue(result["ok"])

    def test_catalog_profiles_counts(self):
        result = check(ROOT)
        self.assertEqual(result["catalog_total"], 121)  # Fase175
        self.assertEqual(result["catalog_status"]["active"], 78)
        self.assertEqual(result["profiles"]["core-lite"], 3)
        self.assertEqual(result["profiles"]["core"], 7)
        self.assertEqual(len(result["runtime_core_lite"]), 3)

    def test_shadow_blocked_not_live(self):
        components = check(ROOT)["components"]
        for cid in ("meta-router", "capability-discovery", "embed-shadow",
                    "proxy-shadow", "skill-registry", "transcript-recall",
                    "context-compression"):
            self.assertEqual(components[cid], "shadow", cid)
        for cid in ("deja-vu", "headroom", "p1-candidates"):
            self.assertEqual(components[cid], "blocked", cid)
        self.assertTrue(set(components.values()) <= STATES)


if __name__ == "__main__":
    unittest.main()
