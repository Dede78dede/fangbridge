"""Deep Engram wrapper tests using deterministic offline subprocess stubs."""
import json
from types import SimpleNamespace
import pytest

@pytest.fixture
def engram(monkeypatch):
    from fangbridge.core import engram as module
    binary = "/offline-test/engram"
    calls = []
    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if argv[0] == binary:
            if argv[1] == "save":
                return SimpleNamespace(stdout="saved-id\n", stderr="", returncode=0)
            if argv[1] == "search":
                return SimpleNamespace(stdout=json.dumps([{"title":"hit", "topic_key":"topic", "content":"matching result"}]), stderr="", returncode=0)
            if argv[1] == "timeline":
                return SimpleNamespace(stdout="first event\nsecond event\n", stderr="", returncode=0)
        request = json.loads(kwargs["input"])
        assert request["jsonrpc"] == "2.0"
        tool = request["params"]["name"]
        assert request["method"] == "tools/call"
        payload = {"synced": 3} if tool == "engram_to_memory" else {"synced": True}
        response = {"jsonrpc":"2.0", "id":1, "result":{"content":[{"type":"text", "text":json.dumps(payload)}]}}
        return SimpleNamespace(stdout=json.dumps(response)+"\n", stderr="", returncode=0)
    monkeypatch.setattr(module.subprocess, "run", run)
    monkeypatch.setattr(module, "ENGRAM_BIN", binary)
    monkeypatch.setattr(module, "MCP_BASE", "/synthetic/public-test-path")
    monkeypatch.setattr(module.os.path, "exists", lambda _path: False)
    instance = module.Engram()
    instance.available = True
    return instance, calls

class TestEngramAvailability:
    def test_engram_availability_is_boolean(self, monkeypatch):
        from fangbridge.core import engram as module
        binary = "/offline-test/engram"
        monkeypatch.setattr(module, "ENGRAM_BIN", binary)
        monkeypatch.setattr(module.os.path, "exists", lambda path: path == binary)
        assert module.Engram().available is True

    def test_engram_singleton(self, monkeypatch):
        from fangbridge.core import engram as module
        monkeypatch.setattr(module, "ENGRAM_BIN", "/offline-test/engram")
        monkeypatch.setattr(module.os.path, "exists", lambda _path: False)
        monkeypatch.setattr(module, "_engram_instance", None)
        assert module.get_engram() is module.get_engram()

class TestEngramSaveSearch:
    def test_save_search_and_timeline_validate_binary_argv(self, engram):
        instance, calls = engram
        assert instance.save("title", "content", category="note", scope="session") == "saved-id"
        found = instance.search("needle", limit=3)
        assert len(found) == 1
        assert {key: found[0][key] for key in ("title", "topic_key", "content")} == {"title":"hit", "topic_key":"topic", "content":"matching result"}
        assert instance.timeline(limit=2) == [{"content":"first event"}, {"content":"second event"}]
        assert calls[0][0] == ["/offline-test/engram", "save", "--title", "title", "--content", "content", "--type", "note", "--scope", "session"]
        assert calls[1][0][1:] == ["search", "needle", "--limit", "3", "--json"]
        assert calls[2][0][1:] == ["timeline", "--limit", "2"]
        assert calls[0][1]["timeout"] == 10
        assert calls[1][1]["timeout"] == 10

    def test_save_preserves_special_characters_and_truncates_content(self, engram):
        instance, calls = engram
        title = "titolo 'citato' café"
        content = "prima riga\n" + "x" * 5100
        assert instance.save(title, content, category="nota", scope="session") == "saved-id"
        assert calls[0][0] == [
            "/offline-test/engram",
            "save",
            "--title",
            title,
            "--content",
            content[:5000],
            "--type",
            "nota",
            "--scope",
            "session",
        ]

class TestEngramSync:
    def test_sync_to_memory_uses_exact_tool_and_decodes_output(self, engram):
        instance, calls = engram
        assert instance.sync_to_memory() == {"synced": 3}
        argv, kwargs = calls[0]
        assert argv == ["python3", "/synthetic/public-test-path/fangbridge_engram_bridge.py"]
        req = json.loads(kwargs["input"])
        assert req["params"] == {"name":"engram_to_memory", "arguments":{"limit":10}}
        assert kwargs["timeout"] == 20
    def test_sync_from_memory_uses_exact_tool_and_decodes_output(self, engram):
        instance, calls = engram
        assert instance.sync_from_memory() == {"synced": True}
        req = json.loads(calls[0][1]["input"])
        assert req["params"] == {"name":"engram_sync", "arguments":{}}
    def test_sync_malformed_response_returns_safe_default(self, engram, monkeypatch):
        instance, _ = engram
        from fangbridge.core import engram as module
        monkeypatch.setattr(
            module.subprocess,
            "run",
            lambda *a, **k: SimpleNamespace(stdout="not-json\n", stderr="", returncode=0),
        )
        assert instance.sync_to_memory() == {"synced":0}
        assert instance.sync_from_memory() == {"synced":False}
    def test_sync_subprocess_error_is_returned(self, engram, monkeypatch):
        instance, _ = engram
        from fangbridge.core import engram as module
        def fail(*args, **kwargs): raise OSError("stub failure")
        monkeypatch.setattr(module.subprocess, "run", fail)
        assert instance.sync_to_memory() == {"synced":0, "error":"stub failure"}
        assert instance.sync_from_memory() == {"synced":False, "error":"stub failure"}

class TestEngramOfflineOperations:
    def test_tool_operation_errors_are_graceful(self, engram, monkeypatch):
        instance, _ = engram
        from fangbridge.core import engram as module
        def fail(*args, **kwargs): raise OSError("offline stub")
        monkeypatch.setattr(module.subprocess, "run", fail)
        assert instance.save("title", "content") is None
        assert instance.search("query") == []
        assert instance.timeline() == []

    def test_missing_binary_never_calls_process_and_stays_safe(self, monkeypatch):
        from fangbridge.core import engram as module
        monkeypatch.setattr(module, "ENGRAM_BIN", "/offline-test/missing-engram")
        monkeypatch.setattr(module.os.path, "exists", lambda path: False)
        def forbidden(*args, **kwargs): pytest.fail("external process must not run without binary")
        monkeypatch.setattr(module.subprocess, "run", forbidden)
        instance = module.Engram()
        assert instance.available is False
        assert instance.save("title", "content") is None
        assert instance.search("query") == []
        assert instance.timeline() == []
