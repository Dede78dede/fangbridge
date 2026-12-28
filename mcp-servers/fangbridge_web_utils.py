#!/usr/bin/env python3
"""FangBridge Web Utils — scraper leggero + news RSS + dedup. Stdlib pura, zero deps.
Tools:
  web_scrape(url)   — estrae testo leggibile da una pagina (html.parser, no browser)
  web_news(sources) — titoli da feed RSS/Atom (urllib + xml.etree)
  web_dedup(path)   — trova file duplicati via hash MD5 (report read-only)
"""

import hashlib
import json
import os
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser


# ═══ 1. WEB SCRAPE (Readability-style, html.parser) ═══
class _TextExtractor(HTMLParser):
    SKIP = {
        "script",
        "style",
        "nav",
        "footer",
        "header",
        "aside",
        "noscript",
        "svg",
        "form",
    }

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip_depth = 0
        self.in_block = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
        elif tag in ("p", "h1", "h2", "h3", "li", "br", "article", "div"):
            self.in_block = True

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip_depth > 0:
            self.skip_depth -= 1
        if tag in ("p", "h1", "h2", "h3", "li", "article", "div"):
            if self.parts and not self.parts[-1].endswith("\n"):
                self.parts.append("\n")

    def handle_data(self, data):
        if self.skip_depth == 0:
            t = " ".join(data.split())
            if t:
                self.parts.append(t + " ")


def web_scrape(url: str, max_chars: int = 4000) -> dict:
    req = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        html = r.read(2_000_000).decode("utf-8", errors="ignore")
    p = _TextExtractor()
    p.feed(html)
    text = "".join(p.parts)
    text = "\n".join(line.strip() for line in text.splitlines() if line.strip())
    return {
        "url": url,
        "text": text[:max_chars],
        "chars": len(text),
        "truncated": len(text) > max_chars,
    }


# ═══ 2. NEWS RSS ═══
FEEDS = {
    "ansa": "https://www.ansa.it/sito/ansait_rss.xml",
    "repubblica": "https://www.repubblica.it/rss/homepage/rss2.0.xml",
    "ilpost": "https://www.ilpost.it/feed/",
    "bbc": "http://feeds.bbci.co.uk/news/rss.xml",
    "hackernews": "https://news.ycombinator.com/rss",
    "reuters": "https://feeds.reuters.com/reuters/topNews",
    "guardian": "https://www.theguardian.com/international/rss",
    "techcrunch": "https://techcrunch.com/feed/",
}


def _parse_feed(content: bytes) -> list:
    items = []
    root = ET.fromstring(content)
    for item in root.iter():
        if item.tag in ("item", "{http://www.w3.org/2005/Atom}entry"):
            title = ""
            for child in item:
                if child.tag.endswith("title"):
                    title = (child.text or "").strip()
                    break
            if title:
                items.append(title)
    return items


def web_news(sources: str = "ansa,bbc,hackernews", limit: int = 5) -> dict:
    selected = [s.strip().lower() for s in sources.split(",") if s.strip()]
    result = {}
    errors = []
    for name in selected:
        url = FEEDS.get(name)
        if not url:
            errors.append(f"{name}: fonte sconosciuta")
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as r:
                items = _parse_feed(r.read(500_000))
            result[name] = items[:limit]
        except Exception as e:
            errors.append(f"{name}: {str(e)[:80]}")
    return {
        "news": result,
        "errors": errors if errors else None,
        "sources_available": list(FEEDS.keys()),
    }


# ═══ 3. DEDUP (hashlib, read-only report) ═══
def web_dedup(path: str, min_size: int = 1024) -> dict:
    path = os.path.expanduser(path)
    hashes = {}
    dup_groups = []
    scanned = 0
    for dirpath, dirs, files in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            fpath = os.path.join(dirpath, f)
            try:
                size = os.path.getsize(fpath)
                if size < min_size:
                    continue
                with open(fpath, "rb") as fh:
                    h = hashlib.md5(fh.read(2_000_000)).hexdigest()
                scanned += 1
                hashes.setdefault(h, []).append(fpath)
            except Exception:
                continue
    for h, paths in hashes.items():
        if len(paths) > 1:
            total = sum(os.path.getsize(p) for p in paths[1:])
            dup_groups.append(
                {"files": paths[:5], "copies": len(paths), "wasted_bytes": total}
            )
    dup_groups.sort(key=lambda g: -g["wasted_bytes"])
    return {
        "scanned": scanned,
        "duplicate_groups": len(dup_groups),
        "wasted_mb": round(sum(g["wasted_bytes"] for g in dup_groups) / 1e6, 1),
        "top_duplicates": dup_groups[:10],
    }


# ═══ MCP HANDLER ═══
def handle(req):
    m = req.get("method", "")
    p = req.get("params", {})
    rid = req.get("id", 1)
    if m == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": rid,
            "result": {
                "tools": [
                    {
                        "name": "web_scrape",
                        "description": "Estrae testo leggibile da una pagina web. Nessun browser, stdlib pura. Usa per leggere articoli/documentazione.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "url": {"type": "string"},
                                "max_chars": {"type": "integer"},
                            },
                            "required": ["url"],
                        },
                    },
                    {
                        "name": "web_news",
                        "description": "Titoli notizie da feed RSS/Atom (8 fonti: ansa, repubblica, ilpost, bbc, hackernews, reuters, guardian, techcrunch). Zero API key.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "sources": {"type": "string"},
                                "limit": {"type": "integer"},
                            },
                        },
                    },
                    {
                        "name": "web_dedup",
                        "description": "Trova file duplicati in una cartella (hash MD5). Report read-only, nessuna cancellazione.",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "path": {"type": "string"},
                                "min_size": {"type": "integer"},
                            },
                            "required": ["path"],
                        },
                    },
                ]
            },
        }
    if m == "tools/call":
        t = p.get("name", "")
        a = p.get("arguments", {})
        try:
            if t == "web_scrape":
                r = web_scrape(a["url"], a.get("max_chars", 4000))
            elif t == "web_news":
                r = web_news(a.get("sources", "ansa,bbc,hackernews"), a.get("limit", 5))
            elif t == "web_dedup":
                r = web_dedup(a["path"], a.get("min_size", 1024))
            else:
                return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(r, ensure_ascii=False)}
                    ]
                },
            }
        except Exception as e:
            return {
                "jsonrpc": "2.0",
                "id": rid,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps({"error": str(e)[:200]})}
                    ]
                },
            }
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601}}


if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop

    run_legacy_loop(handle)
