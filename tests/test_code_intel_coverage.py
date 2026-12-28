"""CodeIntel advanced coverage."""
import sys, os, asyncio, pytest, tempfile
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.agents.code_intel import CodeIntel

class TestCodeIntelCoverage:
    def test_review_python_file(self):
        ci = CodeIntel()
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("import os\ndef main():\n    pass\n")
            path = f.name
        try:
            r = asyncio.run(ci.review(path))
            assert r["lines"] > 0
            assert len(r["functions"]) >= 1
        finally:
            os.unlink(path)
    
    def test_review_empty_file(self):
        ci = CodeIntel()
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("")
            path = f.name
        try:
            r = asyncio.run(ci.review(path))
            assert r["lines"] >= 0
        finally:
            os.unlink(path)
    
    def test_security_scan_on_self(self):
        ci = CodeIntel()
        r = asyncio.run(ci.security_scan(__file__))
        assert "file" in r
