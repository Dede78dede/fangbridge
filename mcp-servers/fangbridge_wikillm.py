# mypy: ignore-errors
#!/usr/bin/env python3
"""MCP server: WikiLLM knowledge access (see docs/CLASSIFICA-99-SERVER.md)."""

import os
import sys

sys.path.insert(0, os.path.expanduser("~/.deepseek/src"))
from fangbridge.core.wikillm import WikiLLM

_wiki = WikiLLM()

TOOLS = [
    ("wiki_search", "Search WikiLLM knowledge", {"query": "string"}),
    ("wiki_list", "List WikiLLM entries", None),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    if name == "wiki_search":
        return _wiki.search(args.get("query", ""))
    return _wiki.list_all()


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-wikillm", "1.0", handler, TOOLS, timeout=30)
