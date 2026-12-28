"""Full CodeIntel tests."""
import sys, os, asyncio, pytest, tempfile
sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))

class TestCodeIntelFull:
    def test_review_python_file(self):
        from fangbridge.agents.code_intel import CodeIntel
        ci = CodeIntel()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as tf:
            tf.write("import os\ndef main():\n    pass\n")
            path = tf.name
        try:
            r = asyncio.run(ci.review(path))
            assert r["lines"] > 0
        finally:
            os.unlink(path)
    def test_security_scan_no_crash(self):
        from fangbridge.agents.code_intel import CodeIntel
        ci = CodeIntel()
        r = asyncio.run(ci.security_scan(__file__))
        assert "file" in r
    @pytest.mark.parametrize("filename", ["nonexistent.py", "/dev/null", ""])
    def test_missing_file_handled(self, filename):
        from fangbridge.agents.code_intel import CodeIntel
        ci = CodeIntel()
        r = asyncio.run(ci.review(filename))
        assert isinstance(r, dict)  # API returns dict — /dev/null has 1 line, 0 functions
