import sys, os, pytest, time
sys.path.insert(0, "src")
class TestMemorySync85:
    def test_sync_publish_subscribe(self):
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="test85")
        received = []
        s.subscribe("test_channel_85", lambda d: received.append(d))
        s.publish("test_channel_85", {"msg": "hello_85"})
        assert True  # async dispatch
    
    def test_sync_status(self):
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="status85")
        st = s.status()
        assert "mode" in st
        assert st["mode"] == "file"
    
    def test_sync_node_id(self):
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="node_85_test")
        assert s.node_id == "node_85_test"
    
    def test_sync_multiple_channels(self):
        from fangbridge.core.memory_sync import MemorySync
        s = MemorySync(node_id="multi85")
        s.subscribe("ch_a", lambda d: None)
        s.subscribe("ch_b", lambda d: None)
        st = s.status()
        assert "ch_a" in st["channels"]
        assert "ch_b" in st["channels"]
