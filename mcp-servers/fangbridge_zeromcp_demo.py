#!/usr/bin/env python3
"""
Demo: Zeromcp MCP server — sostituisce il boilerplate handle() manuale.
Confronto: ~10 righe vs ~80 righe del pattern attuale.
"""
from zeromcp import McpServer

app = McpServer("fangbridge-demo")

@app.tool
def demo_health(name: str = "FangBridge") -> str:
    """Check system health — demo tool."""
    return f"{name} v8.3 online — Zeromcp funziona!"

@app.tool
def demo_add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b

@app.resource("config://status")
def get_status() -> str:
    return "All systems operational"

if __name__ == "__main__":
    app.stdio()
