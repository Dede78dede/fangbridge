#!/usr/bin/env python3
"""FangBridge Geocoding MCP — OpenStreetMap Nominatim, gratuito. MCP #120."""

import json
import urllib.parse
import urllib.request


def geocode(query: str):
    """Forward geocoding: address → coordinates."""
    try:
        url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(query)}&format=json&limit=3"
        req = urllib.request.Request(url, headers={"User-Agent": "FangBridge/8.3"})
        with urllib.request.urlopen(req, timeout=10) as r:
            results = json.loads(r.read())
        return {
            "query": query,
            "results": [
                {
                    "name": r.get("display_name", "")[:100],
                    "lat": r.get("lat"),
                    "lon": r.get("lon"),
                }
                for r in results[:3]
            ],
        }
    except Exception as e:
        return {"error": str(e)[:200]}


def reverse_geocode(lat: float, lon: float):
    """Reverse geocoding: coordinates → address."""
    try:
        url = f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lon}&format=json"
        req = urllib.request.Request(url, headers={"User-Agent": "FangBridge/8.3"})
        with urllib.request.urlopen(req, timeout=10) as r:
            result = json.loads(r.read())
        return {"lat": lat, "lon": lon, "address": result.get("display_name", "")[:200]}
    except Exception as e:
        return {"error": str(e)[:200]}

TOOLS = [
    (
        "geocode",
        "Forward geocoding: address→coordinates (OpenStreetMap, free).",
        {"query": "string"},
    ),
    (
        "reverse_geocode",
        "Reverse geocoding: coordinates→address (OpenStreetMap, free).",
        {"lat": "number", "lon": "number"},
    ),
]


def handler(name, args):
    """Contratto serve(): handler(nome_tool, argomenti) -> dict."""
    if name == "geocode":
        return geocode(args.get("query", ""))
    return reverse_geocode(args.get("lat", 0), args.get("lon", 0))


if __name__ == "__main__":
    from fang_mcp_common import serve

    serve("fangbridge-geocoding", "1.0", handler, TOOLS, timeout=30)
