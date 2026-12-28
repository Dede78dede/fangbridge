import sys, os, asyncio, pytest
sys.path.insert(0, "src")
class TestCodeIntel85:
    def test_code_intel_init(self):
        from fangbridge.agents.code_intel import CodeIntel
        c = CodeIntel()
        assert c is not None
    
    def test_code_intel_review(self):
        from fangbridge.agents.code_intel import CodeIntel
        c = CodeIntel()
        result = asyncio.run(c.review("def hello(): return 'world'"))
        assert result is not None
    
    def test_code_intel_generate(self):
        from fangbridge.agents.code_intel import CodeIntel
        c = CodeIntel()
        result = asyncio.run(c.generate("simple hello world"))
        assert result is not None
    
    def test_code_intel_security(self):
        from fangbridge.agents.code_intel import CodeIntel
        c = CodeIntel()
        result = asyncio.run(c.security_scan("x = input()"))
        assert result is not None
