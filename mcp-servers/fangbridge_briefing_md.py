#!/usr/bin/env python3
"""Fase82 briefing MD compatto; non caricato di default in CodeWhale."""
import os, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from fangbridge.discoverability import briefing

def generate_md():
    md = briefing(ROOT)
    out = Path(os.path.expanduser("~/.deepseek/data/turn_briefing.md"))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md)
    return md

if __name__ == "__main__":
    print(generate_md())
