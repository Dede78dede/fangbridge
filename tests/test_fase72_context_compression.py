import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.context_compression import (HeadroomAdapter,
                                            ReversibleCompressor, evaluate,
                                            synthetic_tool_outputs)
from fangbridge.transcript_recall import CANARY


class TestFase72(unittest.TestCase):
    def test_exact_retrieval_all_synthetic(self):
        for text in synthetic_tool_outputs().values():
            comp = ReversibleCompressor()
            result = comp.compress(text)
            self.assertEqual(comp.retrieve(result.handle), text)
            self.assertLess(result.tokens_out_est, result.tokens_in_est)

    def test_fatal_preserved_and_canary_redacted_in_view(self):
        text = "\n".join([f"INFO ok {i}" for i in range(50)]
                         + [f"FATAL boom token={CANARY}"])
        comp = ReversibleCompressor()
        result = comp.compress(text)
        self.assertIn("FATAL", result.view)
        self.assertNotIn(CANARY, result.view)
        self.assertEqual(comp.retrieve(result.handle), text)

    def test_cache_bounded_eviction_typed(self):
        comp = ReversibleCompressor(max_entries=2)
        handles = [comp.compress(f"payload {i} " * 20).handle
                   for i in range(3)]
        with self.assertRaises(KeyError):
            comp.retrieve(handles[0])
        self.assertFalse(comp.stats()["persistent"])

    def test_eval_exactness_and_blocked(self):
        result = evaluate()
        rows = result["internal_reversible"].values()
        self.assertTrue(all(r["exact_retrieval"] for r in rows))
        self.assertTrue(all(r["fatal_preserved"] in (True, None)
                            for r in rows))
        self.assertEqual(result["headroom"]["status"], "BLOCKED_NOT_ENABLED")

    def test_adapter_blocked_without_pin(self):
        with mock.patch.dict(os.environ,
                             {"FANGBRIDGE_EVAL_ALLOW_EXTERNAL": "1"},
                             clear=False):
            os.environ.pop("FANGBRIDGE_HEADROOM_PINNED_SHA256", None)
            self.assertEqual(HeadroomAdapter().status, "BLOCKED_NOT_ENABLED")


if __name__ == "__main__":
    unittest.main()
