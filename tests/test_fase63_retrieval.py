import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from fangbridge.retrieval import (  # noqa: E402
    CohereRetrieval, DataClass, Doc, Fts5Index, ProviderError, Query,
    bench_embed, metrics, rank_by_embedding,
)

DOCS = [Doc("a", "cats sleep on warm roofs"), Doc("b", "dogs bark at night"),
        Doc("c", "quantum circuits use qubits")]
QUERIES = [Query("q1", "feline resting", frozenset({"a"})),
           Query("q2", "qubits", frozenset({"c"}))]


class FakeEmbed:
    calls = 0

    def embed(self, texts, input_type, data_class=DataClass.PUBLIC):
        self.calls += 1
        table = {"cats": [1.0, 0.0], "dogs": [0.0, 1.0], "quantum": [0.0, 1.0],
                 "feline": [1.0, 0.0], "qubits": [0.0, 1.0]}
        return [table.get(t.split()[0], [0.5, 0.5]) for t in texts]


class TestRetrieval(unittest.TestCase):
    def test_fts5_and_metrics(self):
        index = Fts5Index(DOCS)
        rankings = {q.query_id: index.search(q.text) for q in QUERIES}
        self.assertEqual(rankings["q2"][0], "c")
        r5, r10, mrr = metrics(rankings, QUERIES)
        self.assertGreaterEqual(r10, 0.5)
        self.assertGreater(mrr, 0)

    def test_embedding_rank_and_bench(self):
        self.assertEqual(rank_by_embedding(DOCS, [[1, 0], [0, 1], [0, 1]], [1, 0])[0], "a")
        result = bench_embed("fake", FakeEmbed(), DOCS, QUERIES)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.recall_at_5, 1.0)

    def test_secret_and_internal_rejected_before_transport(self):
        os.environ["COHERE_API_KEY"] = "test-only"
        provider = CohereRetrieval(transport=lambda *a: (_ for _ in ()).throw(AssertionError))
        for dc in (DataClass.SECRET, DataClass.INTERNAL):
            with self.assertRaises(ProviderError):
                provider.embed(["x"], "search_query", dc)


if __name__ == "__main__":
    unittest.main()
