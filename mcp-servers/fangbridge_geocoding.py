#!/usr/bin/env python3
"""FangBridge Geocoding MCP — OpenStreetMap Nominatim, gratuito. MCP #120."""
import json, sys, urllib.request, urllib.parse

def geocode(query: str):
    """Forward geocoding: address → coordinates."""
    try:
        url = f"https://nominatim.openstreetmap.org/search?q={urllib.parse.quote(query)}&format=json&limit=3"
        req = urllib.request.Request(url, headers={"User-Agent": "FangBridge/8.3"})
        with urllib.request.urlopen(req, timeout=10) as r:
            results = json.loads(r.read())
        return {"query": query, "results": [{"name": r.get("display_name","")[:100], "lat": r.get("lat"), "lon": r.get("lon")} for r in results[:3]]}
    except Exception as e:
        return {"error": str(e)[:200]}

def reverse_geocode(lat: float, lon: float):
    """Reverse geocoding: coordinates → address."""
    try:
        url = f"https://nominatim.openstreetmap.org/reverse?lat={lat}&lon={lon}&format=json"
        req = urllib.request.Request(url, headers={"User-Agent": "FangBridge/8.3"})
        with urllib.request.urlopen(req, timeout=10) as r:
            result = json.loads(r.read())
        return {"lat": lat, "lon": lon, "address": result.get("display_name","")[:200]}
    except Exception as e:
        return {"error": str(e)[:200]}

def handle(req):
    m=req.get("method",""); p=req.get("params",{}); rid=req.get("id",1)
    if m=="tools/list":
        return {"jsonrpc":"2.0","id":rid,"result":{"tools":[
            {"name":"geocode","description":"Forward geocoding: address→coordinates (OpenStreetMap, free).",
             "inputSchema":{"type":"object","properties":{"query":{"type":"string"}},"required":["query"]}},
            {"name":"reverse_geocode","description":"Reverse geocoding: coordinates→address (OpenStreetMap, free).",
             "inputSchema":{"type":"object","properties":{"lat":{"type":"number"},"lon":{"type":"number"}},"required":["lat","lon"]}},
        ]}}
    if m=="tools/call":
        t=p.get("name",""); a=p.get("arguments",{})
        if t=="geocode": r=geocode(a.get("query",""))
        elif t=="reverse_geocode": r=reverse_geocode(a.get("lat",0), a.get("lon",0))
        else: return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601}}
        return {"jsonrpc":"2.0","id":rid,"result":{"content":[{"type":"text","text":json.dumps(r,indent=2)}]}}
    return {"jsonrpc":"2.0","id":rid,"error":{"code":-32601,"message":"Unknown"}}

if __name__ == "__main__":
    from fang_mcp_common import run_legacy_loop
    run_legacy_loop(handle)
