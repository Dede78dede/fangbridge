"""FangBridge Code Intelligence — Consolidated async module.

Consolidates: fangbridge_code_agent.py, fangbridge_writer.py,
              fangbridge_code_quality.py, fangbridge_security_scan.py
"""
import asyncio, json, os, subprocess
from typing import Any

class CodeIntel:
    """Unified code intelligence: review, generate, quality, security."""
    
    async def review(self, filepath: str) -> dict[str, Any]:
        """Review code for issues."""
        if not os.path.exists(filepath):
            return {"error": f"File not found: {filepath}"}
        with open(filepath) as f:
            code = f.read()
        lines = code.split('\n')
        return {
            "file": filepath,
            "lines": len(lines),
            "functions": [l.strip() for l in lines if l.strip().startswith('def ')],
            "classes": [l.strip() for l in lines if l.strip().startswith('class ')],
        }
    
    async def generate(self, prompt: str) -> dict[str, Any]:
        """Generate code (delegates to LLM gateway)."""
        from fangbridge.core.gateway import get_gateway
        gw = get_gateway()
        result = await gw.call(prompt)
        return result if result else {}
    
    async def security_scan(self, filepath: str) -> dict[str, Any]:
        """Security scan using bandit."""
        try:
            r = subprocess.run(["bandit", "-q", filepath], capture_output=True, text=True, timeout=30)
            return {"file": filepath, "issues": len(r.stdout.split('\n')) if r.stdout else 0}
        except FileNotFoundError:
            return {"file": filepath, "issues": None, "note": "bandit not installed"}

# Singleton
_code_intel: CodeIntel | None = None

def get_code_intel() -> 'CodeIntel':
    global _code_intel
    if _code_intel is None:
        _code_intel = CodeIntel()
    return _code_intel
