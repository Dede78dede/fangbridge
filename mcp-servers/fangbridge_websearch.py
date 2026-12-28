#!/usr/bin/env python3
"""FangBridge Web Search — DuckDuckGo gratuita, no API key. MCP #117."""



def search(query, max_results=5):
    try:
        try:
            from ddgs import DDGS  # nuovo nome del pacchetto (2026)
        except ImportError:
            from duckduckgo_search import DDGS  # fallback vecchio nome
        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append(
                    {
                        "title": r.get("title", ""),
                        "snippet": r.get("body", "")[:200],
                        "url": r.get("href", ""),
                    }
                )
        return {"query": query, "results": results, "count": len(results)}
    except ImportError:
        return {"error": "pip install ddgs"}
    except Exception as e:
        return {"error": str(e)[:200]}

TOOLS = [
    (
        "ddg_search",
        "Search the web via DuckDuckGo (free, no API key). Alternative to native web_search.",
        {"query": "string", "max_results": "integer"},
        ["query"],
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    return search(args.get("query", ""), args.get("max_results", 5))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve(
        "fangbridge-websearch",
        "1.0",
        handler,
        TOOLS,
        timeout=60,
        aliases={"web_search": "ddg_search"},
    )
