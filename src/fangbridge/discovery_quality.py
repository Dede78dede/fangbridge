"""Fase85 quality gate discovery/skill/memory (stdlib, on-demand)."""
from __future__ import annotations
import json,re
from collections import Counter
from pathlib import Path
from typing import Any
from fangbridge.discoverability import audit as discover_audit, briefing, search
from fangbridge.memory_storage import OWNER_LAYERS
from fangbridge.skill_registry import SkillManifest, scan_roots
ROOT=Path(__file__).resolve().parents[2]
def skill_quality(manifests: list[SkillManifest]) -> dict[str, Any]:
    names=Counter(m.name.lower() for m in manifests); hashes=Counter(m.sha256 for m in manifests)
    issues=[]
    for m in manifests:
        if len(m.description)<30: issues.append({"id":m.id,"issue":"description_short"})
        if not m.tags: issues.append({"id":m.id,"issue":"no_tags_trigger"})
        if any(r.startswith("injection") for r in m.risk_flags): issues.append({"id":m.id,"issue":"injection_excluded"})
    return {"skills":len(manifests),"trusted":sum(m.trusted for m in manifests),
      "duplicate_names":{k:v for k,v in names.items() if v>1},
      "duplicate_hashes":sum(1 for v in hashes.values() if v>1),
      "issues":issues[:20],"issue_count":len(issues),"issue_types":dict(Counter(i["issue"] for i in issues)),
      "body_policy":"progressive disclosure: summary max3, body solo skill scelta <=4000 char"}
def memory_budget(root: Path = ROOT) -> dict[str, Any]:
    brief=briefing(root); tools=search("memoria skill budget",data_class="internal",catalog=json.loads((root/"config/tool-catalog.json").read_text()))
    chars=len(brief)+len(json.dumps(tools,ensure_ascii=False))
    return {"briefing_chars":len(brief),"discover_max3_chars":len(json.dumps(tools,ensure_ascii=False)),
      "estimated_tokens":(chars+3)//4,"budget_tokens":800,"ok":(chars+3)//4<=800,
      "layers":[layer["id"] for layer in OWNER_LAYERS],"owners":list(OWNER_LAYERS)}
def quality_report(root: Path = ROOT, skill_roots: list[str | Path] | None = None) -> dict[str, Any]:
    roots=skill_roots or [root/"skills",Path.home()/".codewhale"/"skills"]
    manifests=scan_roots([Path(r) for r in roots if Path(r).exists()])
    return {"discovery":discover_audit(root),"skill":skill_quality(manifests),"memory":memory_budget(root)}
