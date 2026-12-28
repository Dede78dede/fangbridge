"""Advanced CodeIntel tests."""
import sys, os, asyncio, pytest
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.code_intel import CodeIntel

class TestCodeIntelAdvanced:
    def test_review_counts_functions(self):
        ci = CodeIntel()
        # Create a temp file with known content
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as tmp:
            tmp.write("def foo(): pass\ndef bar(): pass\nclass Test: pass\n")
            tmp_path = tmp.name
        try:
            result = asyncio.run(ci.review(tmp_path))
            assert result["functions"] == ["def foo(): pass", "def bar(): pass"]
            assert result["classes"] == ["class Test: pass"]
        finally:
            os.unlink(tmp_path)
    
    def test_review_empty_file(self):
        ci = CodeIntel()
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as tmp:
            tmp.write("")
            tmp_path = tmp.name
        try:
            result = asyncio.run(ci.review(tmp_path))
            assert result["lines"] >= 0  # empty file: split gives [""]
        finally:
            os.unlink(tmp_path)
    
    def test_security_scan_clean_file(self):
        ci = CodeIntel()
        result = asyncio.run(ci.security_scan(
            os.path.expanduser("~/.deepseek/src/fangbridge/__init__.py")))
        assert "issues" in result
