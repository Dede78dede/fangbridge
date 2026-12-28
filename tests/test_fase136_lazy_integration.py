import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.lazy_integration import plan, self_model

class Fase136(unittest.TestCase):
    def test_self_model_compact_core_levels(self):
        m = self_model(ROOT)
        self.assertEqual(m["runtime_mcp_core_lite"],
                         ["Engram", "codebase-memory", "fangbridge-contract"])
        self.assertEqual(m["levels"]["L0"]["count"], 3)
        self.assertGreaterEqual(m["catalog_entries"], 73)
        self.assertLess(len(json.dumps(m)), 4500)
        self.assertTrue(m["version"].startswith("sha256:"))

    def test_user_prompt_public_arxiv_one_at_a_time(self):
        p = plan("non email, ma paper arxiv", data_class="public")
        self.assertTrue(p["dry_run"])
        self.assertEqual(p["intent_route"]["intents"][0], "paper")
        self.assertTrue(any(s["id"] == "arxiv-subset" and
                            s["decision"] == "admit_lazy_one_at_a_time"
                            for s in p["steps_one_at_a_time"]))

    def test_llm_proposes_ids_admission_decides(self):
        p = plan("task", data_class="internal", proposer="llm",
                 requested_ids=["serena-readonly", "meta-router",
                                "inventato-llm"])
        by = {s["id"]: s for s in p["steps_one_at_a_time"]}
        self.assertEqual(by["serena-readonly"]["decision"], "deny")
        self.assertEqual(by["meta-router"]["decision"], "admit_shadow_only")
        self.assertEqual(by["inventato-llm"]["decision"], "deny")

    def test_secret_and_heavy_and_privileged_denied(self):
        p = plan("x", data_class="secret", proposer="llm",
                 requested_ids=["exa-public", "playwright-public",
                                "profile-privilegiato"])
        self.assertTrue(all(s["decision"] == "deny"
                            for s in p["steps_one_at_a_time"]))

    def test_mcp_profile_requires_restart_not_mid_session(self):
        p = plan("x", data_class="internal", proposer="llm",
                 requested_ids=["profile-matematica"])
        s = p["steps_one_at_a_time"][0]
        if s["decision"] != "deny":
            self.assertIn("restart", s["mechanism"])

if __name__ == "__main__":
    unittest.main()
