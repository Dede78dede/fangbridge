"""Tests for CodeIntel module."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.code_intel import CodeIntel, get_code_intel

class TestCodeIntel:
    def test_review_existing_file(self):
        ci = CodeIntel()
        result = asyncio.run(ci.review(os.path.expanduser("~/.deepseek/src/fangbridge/core/memory.py")))
        assert "file" in result
        assert "lines" in result
        assert "functions" in result
    
    def test_review_missing_file(self):
        ci = CodeIntel()
        result = asyncio.run(ci.review("/nonexistent/file.py"))
        assert "error" in result
    
    def test_security_scan(self):
        ci = CodeIntel()
        result = asyncio.run(ci.security_scan(os.path.expanduser("~/.deepseek/src/fangbridge/core/memory.py")))
        assert "file" in result
        assert "issues" in result

class TestCodeIntelSingleton:
    def test_same_instance(self):
        c1 = get_code_intel()
        c2 = get_code_intel()
        assert c1 is c2
