"""V7.0.0 P4: Distributed Memory Sync tests."""
import sys, os, time, pytest
sys.path.insert(0, "src")
from fangbridge.core.memory_sync import MemorySync, get_sync

class TestMemorySync:
    def test_sync_init_file_mode(self):
        """Sync initializes in file mode (Redis not required)."""
        s = MemorySync(node_id="test-node")
        assert s.mode == "file"
        assert s.node_id == "test-node"
    
    def test_publish_writes_file(self):
        """Publish writes to sync file."""
        s = MemorySync(node_id="node-A")
        s.publish("test_channel", {"msg": "hello"})
        fpath = os.path.join(os.environ.get("FB_SYNC_DIR", os.path.expanduser("~/.deepseek/data/sync")), "test_channel.jsonl")
        assert os.path.exists(fpath)
    
    def test_sync_memory_high_level(self):
        """High-level sync_memory writes to file."""
        s = MemorySync(node_id="test")
        s.sync_memory("distributed test memory")
        fpath = os.path.join(os.environ.get("FB_SYNC_DIR", os.path.expanduser("~/.deepseek/data/sync")), "memory.jsonl")
        assert os.path.exists(fpath)
    
    def test_sync_engram(self):
        """sync_engram writes to file."""
        s = MemorySync(node_id="test")
        s.sync_engram("test title", "test content")
        fpath = os.path.join(os.environ.get("FB_SYNC_DIR", os.path.expanduser("~/.deepseek/data/sync")), "engram.jsonl")
        assert os.path.exists(fpath)
    
    def test_status(self):
        """Status reports mode and channels."""
        s = MemorySync(node_id="s1")
        s.subscribe("ch1", lambda d: None)
        st = s.status()
        assert st["mode"] == "file"
        assert "ch1" in st["channels"]
    
    def test_singleton(self):
        """get_sync returns same instance."""
        s1 = get_sync()
        s2 = get_sync()
        assert s1 is s2
    
    def test_subscribe_multiple(self):
        """Multiple subscribers on same channel."""
        s = MemorySync(node_id="multi")
        results = []
        s.subscribe("shared", lambda d: results.append(1))
        s.subscribe("shared", lambda d: results.append(2))
        assert len(s._listeners["shared"]) == 2
