import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fangbridge.free_pool.ledger import Ledger  # noqa: E402
from fangbridge.free_pool.router import (  # noqa: E402
    SUBAGENT_PROFILES, ProviderHealth, rank_providers, score_provider,
)
from fangbridge.free_pool.types import DataClass, Provider, Quota  # noqa: E402


def prov(name, rpd=100, ctx=32000, free=True):
    return Provider(name, "m", "https://example.invalid/v1", None, free,
                    DataClass.PUBLIC, Quota(rpm=10, rpd=rpd, verified_on="2026-12-24"),
                    max_context_tokens=ctx)


class TestFase64Router(unittest.TestCase):
    def test_rank_quality_latency(self):
        fast = prov("fast")
        slow = prov("slow")
        health = {
            "fast": ProviderHealth("fast", 10, 10, 0, 0, 500, 900),
            "slow": ProviderHealth("slow", 10, 5, 3, 5, 9000, 30000),
        }
        ranked = rank_providers([slow, fast], health)
        self.assertEqual(ranked[0].provider.name, "fast")
        self.assertGreater(ranked[0].score, ranked[1].score)

    def test_paid_and_context_excluded(self):
        self.assertLess(score_provider(prov("paid", free=False), None).score, 0)
        ranked = rank_providers([prov("small", ctx=7000)], {}, context_tokens=16000)
        self.assertEqual(ranked, [])

    def test_profiles_public_only_budgets(self):
        self.assertTrue(SUBAGENT_PROFILES)
        for profile in SUBAGENT_PROFILES.values():
            self.assertIs(profile.data_class, DataClass.PUBLIC)
            self.assertLessEqual(profile.tool_schema_budget, 3500)
            self.assertIn("mai paid", profile.escalation + " mai paid")

    def test_ledger_health(self):
        ledger = Ledger()
        ledger.record("fast", "m", "code-public-fast", "public", status=200,
                      latency_ms=100, outcome="success")
        ledger.record("fast", "m", "code-public-fast", "public", status=429,
                      latency_ms=300, outcome="error")
        health = ledger.provider_health()["fast"]
        self.assertEqual(health["calls"], 2)
        self.assertEqual(health["success"], 1)
        self.assertEqual(health["errors"], 1)
        self.assertEqual(health["latency_p95_ms"], 300.0)


if __name__ == "__main__":
    unittest.main()
