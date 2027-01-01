"""E2E Level 2: multi-module memory workflow on a temporary SQLite file."""
import asyncio

import pytest


@pytest.fixture
def isolated_memory(tmp_path):
    from fangbridge.core.memory import MemoryStore

    with MemoryStore(str(tmp_path / "memory.db")) as memory:
        yield memory


class TestE2ELevel2:
    def test_memory_store_search_workflow(self, isolated_memory):
        """Store → search → verify records only in this test's database."""
        texts = [f"e2e synthetic memory marker {i}" for i in range(5)]
        stored_ids = {asyncio.run(isolated_memory.store(text)) for text in texts}

        results = asyncio.run(isolated_memory.search("e2e synthetic memory marker", top_k=5))
        assert results, "No results found in the temporary memory database"
        assert any(
            result.get("content") in texts and result.get("id") in stored_ids
            for result in results
        )
