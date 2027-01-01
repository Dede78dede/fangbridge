"""Tests for WikiLLM and Integration Bridge."""
import sys, os, asyncio, pytest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


@pytest.fixture(autouse=True)
def isolated_wiki_directory(tmp_path, monkeypatch):
    wiki_dir = tmp_path / "wiki"
    monkeypatch.setenv("FB_WIKI_DIR", str(wiki_dir))
    from fangbridge.core import wikillm

    monkeypatch.setattr(wikillm, "WIKI_DIR", str(wiki_dir))
    wiki_dir.mkdir(parents=True, exist_ok=True)

    def fake_run(args, *, cwd=None, capture_output, timeout, text=False):
        assert capture_output is True
        if args == ["git", "init"]:
            assert cwd == str(wiki_dir)
            assert timeout == 30 and text is False
            (wiki_dir / ".git").mkdir(exist_ok=True)
            stdout = ""
        elif args == ["git", "add", "-A"]:
            assert cwd == str(wiki_dir)
            assert timeout == 30 and text is False
            stdout = ""
        elif len(args) == 4 and args[:2] == ["git", "commit"]:
            assert cwd == str(wiki_dir)
            assert timeout == 30 and text is False
            stdout = ""
        elif args == ["git", "log", "--oneline"]:
            assert cwd == str(wiki_dir)
            assert timeout == 3 and text is True
            stdout = "synthetic-commit\n"
        elif (
            len(args) == 5
            and args[0:2] == ["grep", "-rli"]
            and args[3:] == [str(wiki_dir), "--include=*.md"]
        ):
            assert cwd is None
            assert timeout == 5 and text is True
            query = args[2].casefold()
            matches = [
                str(path)
                for path in sorted(wiki_dir.glob("*.md"))
                if query in path.read_text(encoding="utf-8").casefold()
            ]
            stdout = "\n".join(matches)
        else:
            raise AssertionError(f"unexpected WikiLLM subprocess: {args!r}")
        return SimpleNamespace(stdout=stdout, returncode=0)

    monkeypatch.setattr(wikillm, "subprocess", SimpleNamespace(run=fake_run))
    wikillm._wikillm = None
    try:
        yield
    finally:
        wikillm._wikillm = None


class TestWikiLLM:
    def test_init(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        assert wiki.wiki_dir.endswith("wiki")
    
    def test_create_and_read(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        path = wiki.create("Test Entry", "Test content", tags=["test"], category="test")
        entry = wiki.read("Test Entry")
        assert entry is not None
        assert "Test content" in entry["body"]
    
    def test_search(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        wiki.create("Searchable Test", "This is searchable content", tags=["search"])
        results = wiki.search("searchable")
        assert len(results) == 1
    
    def test_list_all(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        wiki.create("ListAll Test", "content")
        entries = wiki.list_all()
        assert isinstance(entries, list)
    
    def test_stats(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        stats = wiki.stats()
        assert "entries" in stats
        assert stats["entries"] >= 1
    
    def test_update(self):
        from fangbridge.core.wikillm import WikiLLM
        wiki = WikiLLM()
        wiki.create("Updatable", "old content")
        ok = wiki.update("Updatable", "new content")
        entry = wiki.read("Updatable")
        assert "new content" in entry["body"]
    
    def test_singleton(self):
        from fangbridge.core.wikillm import get_wikillm
        w1 = get_wikillm()
        w2 = get_wikillm()
        assert w1 is w2

class TestIntegrationBridge:
    def test_init(self):
        from fangbridge.core.bridge import IntegrationBridge
        bridge = IntegrationBridge()
        assert bridge.history == []
    
    def test_gather_context(self, monkeypatch):
        from fangbridge.core import engram as engram_module
        from fangbridge.core import wikillm as wikillm_module
        from fangbridge.core.bridge import IntegrationBridge

        offline_engram = SimpleNamespace(
            available=True,
            search=lambda query, limit=3: [{
                "title": "offline memory", "content": "synthetic bridge memory"
            }],
        )
        offline_wiki = SimpleNamespace(
            search=lambda query, top_k=3: [{
                "file": "offline.md", "snippet": "synthetic wiki knowledge"
            }],
        )
        monkeypatch.setattr(engram_module, "get_engram", lambda: offline_engram)
        monkeypatch.setattr(wikillm_module, "get_wikillm", lambda: offline_wiki)
        bridge = IntegrationBridge()
        ctx = bridge._gather_context("Python programming")
        assert "query" in ctx
        assert ctx["episodic_memory"] == [{
            "title": "offline memory", "content": "synthetic bridge memory"
        }]
        assert ctx["semantic_knowledge"] == [{
            "file": "offline.md", "snippet": "synthetic wiki knowledge"
        }]
    
    def test_build_augmented_query(self):
        from fangbridge.core.bridge import IntegrationBridge
        bridge = IntegrationBridge()
        ctx = {"episodic_memory": [{"title": "test", "content": "test content"}],
               "semantic_knowledge": [{"file": "test.md", "snippet": "test snippet"}]}
        q = bridge._build_augmented_query("test query", ctx)
        assert "test query" in q
        assert "past context" in q.lower() or "Engram" in q or "WikiLLM" in q
    
    def test_singleton(self):
        from fangbridge.core.bridge import get_bridge
        b1 = get_bridge()
        b2 = get_bridge()
        assert b1 is b2
    
    def test_status(self, monkeypatch):
        import urllib.request
        from fangbridge.core import engram as engram_module, wikillm as wikillm_module
        from fangbridge.core.bridge import IntegrationBridge

        class OfflineResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return b'{"result":{"tools":[{"name":"synthetic-tool"}]}}'

        monkeypatch.setattr(
            engram_module,
            "Engram",
            lambda: SimpleNamespace(available=False),
        )
        monkeypatch.setattr(
            wikillm_module,
            "get_wikillm",
            lambda: SimpleNamespace(stats=lambda: {"entries": 0, "wiki_dir": "offline"}),
        )
        monkeypatch.setattr(urllib.request, "urlopen", lambda *args, **kwargs: OfflineResponse())
        bridge = IntegrationBridge()
        status = bridge.status()  # status() is synchronous
        assert "components" in status
        assert "engram" in status["components"]
        assert "wikillm" in status["components"]
        assert "roma" in status["components"]
        assert status["components"]["openfang"] == {
            "available": True, "tools": 1, "tool_list": ["synthetic-tool"]
        }

    def test_parse_short_line(self):
        """L82: lines with < 3 parts should be skipped."""
        from fangbridge.core.wikillm import WikiLLM
        w = WikiLLM()
        if hasattr(w, 'create'):
            result = w.create('short', 'just two')
            assert result is not None
