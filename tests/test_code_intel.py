"""Tests for CodeIntel module."""
import sys, os, asyncio, pytest
from pathlib import Path
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))
from fangbridge.agents.code_intel import CodeIntel, get_code_intel

class TestCodeIntel:
    def test_review_existing_file(self):
        ci = CodeIntel()
        result = asyncio.run(ci.review(str(REPOSITORY_ROOT / "src/fangbridge/core/memory.py")))
        assert "file" in result
        assert "lines" in result
        assert "functions" in result
    
    def test_review_missing_file(self):
        ci = CodeIntel()
        result = asyncio.run(ci.review("/nonexistent/file.py"))
        assert "error" in result
    
    def test_security_scan(self):
        ci = CodeIntel()
        result = asyncio.run(ci.security_scan(str(REPOSITORY_ROOT / "src/fangbridge/core/memory.py")))
        assert "file" in result
        assert "issues" in result

class TestCodeIntelSingleton:
    def test_same_instance(self):
        c1 = get_code_intel()
        c2 = get_code_intel()
        assert c1 is c2
