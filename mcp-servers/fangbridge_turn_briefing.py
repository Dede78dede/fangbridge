#!/usr/bin/env python3
"""Fase82 briefing JSON compatto da component-state/catalogo/budget."""
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.discoverability import audit, briefing, load_catalog

def generate():
    catalog = load_catalog(ROOT / "config/tool-catalog.json")
    counts = {}
    for e in catalog["entries"]:
        counts[e["state"]] = counts.get(e["state"], 0) + 1
    data = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "core_lite": ["codebase-memory", "Engram", "fangbridge-contract"],
            "catalog_entries": len(catalog["entries"]), "states": counts,
            "routing": {"public": "free prima", "internal_explore": "Flash low",
                        "execute": "Pro low", "critical_review": "Pro high",
                        "secret": "mai free/web"},
            "budget": {"phase_miss_cap": 50000, "interactive_miss_cap": 20000},
            "discover": "scripts/fang-discover route \"<bisogno>\"",
            "briefing_md": briefing(ROOT), "audit_ok": audit(ROOT)["ok"]}
    out = Path(os.path.expanduser("~/.deepseek/data/turn_briefing.json"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return data

if __name__ == "__main__":
    print(json.dumps(generate(), indent=2, ensure_ascii=False))
