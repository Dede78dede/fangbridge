"""Logging edge case tests."""
import sys, os, json, pytest, tempfile
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.utils.logging import info, warn, error, set_uuid, get_uuid, init_logger

class TestLoggingEdge:
    def test_multiple_servers(self):
        """Different servers log to different files."""
        init_logger("server_a")
        set_uuid("uuid-a")
        info("message from A")
        
        init_logger("server_b")
        set_uuid("uuid-b")
        info("message from B")
        
        # Both files should exist
        import os
        log_dir = os.path.expanduser("~/.deepseek/logs")
        assert os.path.exists(f"{log_dir}/server_a.json.log")
        assert os.path.exists(f"{log_dir}/server_b.json.log")
    
    def test_uuid_persistence(self):
        """UUID persists across log calls."""
        set_uuid("persistent-uuid")
        assert get_uuid() == "persistent-uuid"
        set_uuid(None)  # Reset
    
    def test_info_no_extra(self):
        """info() works without extra kwargs."""
        init_logger("test_info")
        info("simple message")  # Should not raise
