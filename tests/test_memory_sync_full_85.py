import sys, os, pytest, time
sys.path.insert(0, "src")
class TestMemorySyncFull85:
    def test_sync_publish_multiple(self):
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="full85")
        for i in range(3):
            s.publish(f"ch_full_{i}", {"index": i})
        st = s.status()
        assert "channels" in st
    
    def test_sync_mode_file(self):
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="mode_test")
        assert s.mode == "file"
    
    def test_sync_singleton(self):
        from fangbridge.core.memory_sync import get_sync
        s1 = get_sync()
        s2 = get_sync()
        assert s1 is s2
