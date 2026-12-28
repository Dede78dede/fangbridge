
import sys, os, pytest
sys.path.insert(0, "src")
class TestMemorySyncCoverage:
    def test_sync_multiple_nodes(self):
        from fangbridge.core.memory_sync import MemorySync
        s1 = MemorySync(node_id="a")
        s2 = MemorySync(node_id="b")
        received = []
        s2.subscribe("shared", lambda d: received.append(d))
        s1.publish("shared", {"msg": "hello"})
        assert len(received) == 0  # Different node, needs polling
        assert s1.mode == "file"
    
    def test_sync_mode_file(self):
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync()
        assert s.mode == "file"
    
    def test_sync_status_channels(self):
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="status-test")
        s.subscribe("ch1", lambda d: None)
        st = s.status()
        assert "ch1" in st["channels"]
