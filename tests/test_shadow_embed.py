import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fangbridge.retrieval import DataClass, EmbedShadow, ProviderError  # noqa: E402


class FakeProvider:
    name = "fake"
    embed_model = "fake-v1"

    def __init__(self):
        self.calls = 0

    def embed(self, texts, input_type, data_class=DataClass.PUBLIC):
        self.calls += 1
        return [[float(len(t)), 1.0] for t in texts]


class TestShadowEmbed(unittest.TestCase):
    def test_cache_hit_and_ledger(self):
        with tempfile.TemporaryDirectory() as td:
            provider = FakeProvider()
            shadow = EmbedShadow(provider, Path(td) / "cache.sqlite3")
            first = shadow.embed(["alpha", "beta"], "search_document")
            second = shadow.embed(["alpha", "beta"], "search_document")
            self.assertEqual(first, second)
            self.assertEqual(provider.calls, 1)
            summary = shadow.summary()
            self.assertEqual(summary["cache_hits"], 2)
            self.assertEqual(summary["quota_units_texts_uncached"], 2)
            self.assertEqual(oct(Path(td, "cache.sqlite3").stat().st_mode)[-3:], "600")

    def test_input_type_separates_cache(self):
        with tempfile.TemporaryDirectory() as td:
            provider = FakeProvider()
            shadow = EmbedShadow(provider, Path(td) / "cache.sqlite3")
            shadow.embed(["alpha"], "search_document")
            shadow.embed(["alpha"], "search_query")
            self.assertEqual(provider.calls, 2)

    def test_secret_internal_rejected_before_provider(self):
        with tempfile.TemporaryDirectory() as td:
            provider = FakeProvider()
            shadow = EmbedShadow(provider, Path(td) / "cache.sqlite3")
            for dc in (DataClass.SECRET, DataClass.INTERNAL):
                with self.assertRaises(ProviderError):
                    shadow.embed(["x"], "search_query", dc)
            self.assertEqual(provider.calls, 0)


if __name__ == "__main__":
    unittest.main()
