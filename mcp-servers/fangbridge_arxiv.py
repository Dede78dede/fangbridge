#!/usr/bin/env python3
"""FangBridge ArXiv — ricerca paper scientifici via API arXiv (gratuita, no key).
Stdlib puro: urllib + xml.etree. Per ricerca matematica (Kaprekar) e scientifica.
Tools:
  arxiv_search(query, max_results)  — cerca per keyword
  arxiv_details(arxiv_id)           — dettagli paper per ID (es. 1710.06308)
  arxiv_recent(category, max_results) — ultimi paper per categoria (es. math.GM)
"""

import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ARXIV = "https://export.arxiv.org/api/query"
ATOM = "{http://www.w3.org/2005/Atom}"
AR = "{http://arxiv.org/schemas/atom}"

UA = "Mozilla/5.0 (X11; Linux x86_64; rv:133.0) Gecko/20100101 Firefox/133.0"


def _fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode()


def _entry_to_paper(entry):
    def text(tag):
        el = entry.find(tag)
        return " ".join(el.text.split()) if el is not None and el.text else ""

    arxiv_id = text(ATOM + "id").split("/abs/")[-1]
    pdf = "https://arxiv.org/pdf/" + arxiv_id
    authors = [
        au.find(ATOM + "name").text
        for au in entry.findall(ATOM + "author")
        if au.find(ATOM + "name") is not None
    ]
    cat_el = entry.find(AR + "primary_category")
    return {
        "id": arxiv_id,
        "title": text(ATOM + "title"),
        "authors": authors[:6],
        "summary": text(ATOM + "summary")[:500],
        "published": text(ATOM + "published")[:10],
        "pdf": pdf,
        "category": cat_el.get("term") if cat_el is not None else "",
    }


def arxiv_search(query, max_results=5, start=0):
    """Cerca paper su arXiv per keyword. Ritorna titolo, autori, abstract, link."""
    q = urllib.parse.quote(query)
    n = max(1, min(int(max_results), 20))
    url = "%s?search_query=all:%s&start=%d&max_results=%d" % (ARXIV, q, int(start), n)
    root = ET.fromstring(_fetch(url))
    papers = [_entry_to_paper(e) for e in root.findall(ATOM + "entry")]
    return {"query": query, "papers": papers, "count": len(papers)}


def arxiv_details(arxiv_id):
    """Dettagli completi di un paper per arXiv ID (es. 1710.06308 o 1710.06308v1)."""
    url = "%s?id_list=%s" % (ARXIV, urllib.parse.quote(str(arxiv_id).strip()))
    root = ET.fromstring(_fetch(url))
    entries = root.findall(ATOM + "entry")
    if not entries:
        return {"error": "paper non trovato: %s" % arxiv_id}
    return {"paper": _entry_to_paper(entries[0])}


def arxiv_recent(category, max_results=5):
    """Ultimi paper per categoria arXiv (es. math.GM, math.NT, math.DS)."""
    n = max(1, min(int(max_results), 20))
    url = (
        "%s?search_query=cat:%s&sortBy=submittedDate&sortOrder=descending&max_results=%d"
        % (ARXIV, urllib.parse.quote(category), n)
    )
    root = ET.fromstring(_fetch(url))
    papers = [_entry_to_paper(e) for e in root.findall(ATOM + "entry")]
    return {"category": category, "papers": papers, "count": len(papers)}


TOOLS = [
    (
        "arxiv_search",
        "Cerca paper scientifici su arXiv per keyword. Restituisce titolo, autori, abstract, PDF.",
        {"query": "string", "max_results": "integer", "start": "integer"},
        ["query"],
    ),
    (
        "arxiv_details",
        "Dettagli completi di un paper per arXiv ID (es. 1710.06308).",
        {"arxiv_id": "string"},
    ),
    (
        "arxiv_recent",
        "Ultimi paper per categoria arXiv (es. math.GM, math.NT).",
        {"category": "string", "max_results": "integer"},
        ["category"],
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    if name == "arxiv_search":
        return arxiv_search(
            args.get("query", ""), args.get("max_results", 5), args.get("start", 0)
        )
    if name == "arxiv_details":
        return arxiv_details(args.get("arxiv_id", ""))
    if name == "arxiv_recent":
        return arxiv_recent(args.get("category", ""), args.get("max_results", 5))
    return {"error": "tool sconosciuto: %s" % name}


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-arxiv", "1.0", handler, TOOLS, timeout=60)
