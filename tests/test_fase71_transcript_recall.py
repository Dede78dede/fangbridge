import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from fangbridge.transcript_recall import (CANARY, DejaAdapter,
                                          TranscriptRecall, evaluate,
                                          redact, synthetic_transcripts)


class TestFase71(unittest.TestCase):
    def test_redact_forms(self):
        text = (f"token={CANARY} Authorization: Bearer abcdefgh1234 "
                "api_key=sk-abcdefgh12345678 password: hunter2secret")
        clean, counts = redact(text)
        self.assertNotIn(CANARY, clean)
        self.assertNotIn("abcdefgh1234", clean)
        self.assertNotIn("hunter2secret", clean)
        self.assertGreaterEqual(sum(counts.values()), 3)

    def test_index_never_stores_canary(self):
        docs, _ = synthetic_transcripts()
        index = TranscriptRecall(docs)
        for doc in docs:
            self.assertNotIn(CANARY, index.stored_text(doc.id))

    def test_eval_hit_and_zero_leak(self):
        result = evaluate()
        self.assertGreaterEqual(result["fts5_redacted"]["hit_at_5"], 0.9)
        self.assertEqual(result["fts5_redacted"]["canary_leak_queries"], 0)
        self.assertFalse(result["fts5_redacted"]["canary_in_stored_index"])
        self.assertEqual(result["deja_vu"]["status"], "BLOCKED_NOT_ENABLED")

    def test_adapter_blocked_without_pin_even_if_enabled(self):
        with mock.patch.dict(os.environ,
                             {"FANGBRIDGE_EVAL_ALLOW_EXTERNAL": "1"},
                             clear=False):
            os.environ.pop("FANGBRIDGE_DEJA_PINNED_SHA256", None)
            self.assertEqual(DejaAdapter(binary="/bin/true").status,
                             "BLOCKED_NOT_ENABLED")

    def test_adapter_hash_mismatch_blocked(self):
        env = {"FANGBRIDGE_EVAL_ALLOW_EXTERNAL": "1",
               "FANGBRIDGE_DEJA_PINNED_SHA256": "0" * 64}
        with mock.patch.dict(os.environ, env, clear=False):
            self.assertEqual(DejaAdapter(binary="/bin/true").status,
                             "BLOCKED_HASH_MISMATCH")


if __name__ == "__main__":
    unittest.main()
