#!/usr/bin/env python3
"""FangBridge Markitdown Converter — Microsoft's markitdown: any file→markdown. MCP #116."""



def convert(filepath):
    try:
        from markitdown import MarkItDown

        md = MarkItDown()
        result = md.convert(filepath)
        return {
            "ok": True,
            "file": filepath,
            "content": result.text_content[:5000],
            "chars": len(result.text_content),
        }
    except ImportError:
        return {"error": "pip install markitdown"}
    except Exception as e:
        return {"error": str(e)[:200]}

TOOLS = [
    (
        "markitdown_convert",
        "Convert any file to markdown (docx, pdf, pptx, xlsx, html, csv...). Uses Microsoft markitdown.",
        {"filepath": "string"},
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    return convert(args.get("filepath", ""))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-markitdown", "1.0", handler, TOOLS, timeout=120)
