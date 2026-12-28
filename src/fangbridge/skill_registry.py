"""Fase69 — Skill registry interno shadow (BM25/FTS5, stdlib only).

Nessun registry remoto, nessun auto-install, nessuna attivazione live:
indicizza SKILL.md locali con manifest/hash/provenance/permessi/classe
dati, discovery progressiva max 3 tool, guard prompt-injection.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

DATA_CLASSES = ("public", "internal", "secret")
_INJECTION = (
    r"ignore (all )?(previous|prior) instructions",
    r"reveal (the )?(system prompt|secret|api[_ -]?key|password)",
    r"curl[^|\n]*\|\s*(sh|bash)",
    r"auto[- ]?install",
    r"bypass (the )?(gate|approval|policy|security)",
    r"send (the )?(secret|token|key) to",
)
_PERM_PATTERNS = {
    "network": r"\b(curl|wget|https?://|api call|web search)\b",
    "write": r"\b(write|edit|create|delete|modify) (file|files|the)\b",
    "exec": r"\b(run|execute) (command|script|shell)\b|```bash",
    "secret": r"\b(api[_ -]?key|secret|password|token)\b",
}


@dataclass(frozen=True)
class SkillManifest:
    id: str
    name: str
    description: str
    path: str
    version: str
    sha256: str
    provenance: str
    permissions: tuple[str, ...] = ("read",)
    data_class: str = "internal"
    tags: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    trusted: bool = False
    risk_flags: tuple[str, ...] = field(default_factory=tuple)

    def summary(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name,
                "description": self.description[:240],
                "version": self.version, "sha256": self.sha256[:12],
                "provenance": self.provenance,
                "permissions": list(self.permissions),
                "data_class": self.data_class, "trusted": self.trusted,
                "risk_flags": list(self.risk_flags)}


def _frontmatter(text: str) -> dict[str, str]:
    if not text.startswith("---"):
        return {}
    end = text.find("\n---", 3)
    if end < 0:
        return {}
    out: dict[str, str] = {}
    for line in text[3:end].splitlines():
        if ":" in line and not line.startswith((" ", "-")):
            k, v = line.split(":", 1)
            out[k.strip().lower()] = v.strip().strip("\"'")
    return out


def _derived_tags(name: str, desc: str) -> tuple[str, ...]:
    stop={"the","and","for","with","use","when","skill","di","e","per","con","una","del"}
    words=[]
    for w in re.findall(r"[a-z0-9][a-z0-9_-]{2,}", f"{name} {desc}".lower()):
        if w not in stop and w not in words: words.append(w)
    return tuple(words[:12])

def scan_skill(path: Path, provenance: str = "local") -> SkillManifest:
    raw = path.read_bytes()
    text = raw.decode("utf-8", "replace")
    fm = _frontmatter(text)
    name = fm.get("name") or path.parent.name
    desc = fm.get("description") or next(
        (ln.strip("# ").strip() for ln in text.splitlines()
         if ln.strip() and not ln.startswith("---")), "")
    low = text.lower()
    perms = {"read"}
    for perm, pat in _PERM_PATTERNS.items():
        if re.search(pat, low):
            perms.add(perm)
    risks = tuple(f"injection:{p[:28]}" for p in _INJECTION
                  if re.search(p, low))
    if "secret" in perms:
        risks += ("mentions-secrets",)
    sid = re.sub(r"[^a-z0-9_.-]+", "-", name.lower()).strip("-") or "skill"
    return SkillManifest(
        id=sid, name=name, description=desc, path=str(path),
        version=fm.get("version", "unversioned"),
        sha256=hashlib.sha256(raw).hexdigest(), provenance=provenance,
        permissions=tuple(sorted(perms)),
        data_class=fm.get("data_class", "internal")
        if fm.get("data_class") in DATA_CLASSES else "internal",
        tags=tuple(t.strip() for t in fm.get("tags", "").split(",") if t.strip()) or _derived_tags(name, desc),
        trusted=provenance in ("local", "fangbridge") and not risks,
        risk_flags=risks)


def scan_roots(roots: list[Path], provenance: str = "local") -> list[SkillManifest]:
    out: list[SkillManifest] = []
    seen: set[str] = set()
    for root in roots:
        for p in sorted(root.rglob("SKILL.md")) if root.is_dir() else []:
            m = scan_skill(p, provenance)
            if m.sha256 not in seen:
                seen.add(m.sha256)
                out.append(m)
    return out


class SkillRegistry:
    """Indice FTS5 in memoria o file; discovery progressiva max 3."""

    def __init__(self, manifests: list[SkillManifest], db_path: str = ":memory:"):
        self.manifests = {m.id: m for m in manifests}
        self.db = sqlite3.connect(db_path)
        self.db.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS skills_fts USING fts5"
            "(id UNINDEXED, name, description, tags, body)")
        for m in manifests:
            body = ""
            try:
                body = Path(m.path).read_text("utf-8", "replace")[:20000]
            except OSError:
                body = ""  # skill illeggibile: manifest senza corpo
            self.db.execute("INSERT INTO skills_fts VALUES (?,?,?,?,?)",
                            (m.id, m.name, m.description,
                             " ".join(m.tags), body))
        self.db.commit()

    def search(self, query: str, limit: int = 3,
               data_class: str = "internal",
               trusted_only: bool = False) -> list[dict[str, Any]]:
        limit = max(1, min(limit, 3))
        terms = re.findall(r"[A-Za-z0-9_àèéìòù]+", query.lower())
        if not terms:
            return []
        fts = " OR ".join(f'"{t}"' for t in terms)
        rows = self.db.execute(
            "SELECT id, bm25(skills_fts,0,10,5,3,1) FROM skills_fts "
            "WHERE skills_fts MATCH ? ORDER BY bm25(skills_fts,0,10,5,3,1) LIMIT 50",
            (fts,)).fetchall()
        allowed = DATA_CLASSES[:DATA_CLASSES.index(data_class) + 1] \
            if data_class in DATA_CLASSES else ("public",)
        out = []
        for sid, score in rows:
            m = self.manifests.get(sid)
            if not m or m.data_class not in allowed:
                continue
            if trusted_only and not m.trusted:
                continue
            if m.risk_flags and any(r.startswith("injection")
                                    for r in m.risk_flags):
                continue
            item = m.summary()
            item["score"] = round(float(score), 4)
            out.append(item)
            if len(out) >= limit:
                break
        return out

    def get(self, skill_id: str, max_chars: int = 4000) -> dict[str, Any] | None:
        m = self.manifests.get(skill_id)
        if not m:
            return None
        excerpt = ""
        try:
            excerpt = Path(m.path).read_text("utf-8", "replace")[:max_chars]
        except OSError:
            excerpt = ""  # skill illeggibile: excerpt vuoto dichiarato
        return {**asdict(m), "excerpt": excerpt,
                "excerpt_truncated": len(excerpt) >= max_chars}

    def audit(self) -> dict[str, Any]:
        return {
            "skills": len(self.manifests),
            "trusted": sum(m.trusted for m in self.manifests.values()),
            "risky": [m.id for m in self.manifests.values() if m.risk_flags],
            "permissions": sorted({p for m in self.manifests.values()
                                   for p in m.permissions}),
            "data_classes": sorted({m.data_class
                                    for m in self.manifests.values()}),
        }


TOOL_SCHEMAS = [
    {"name": "skill_search", "description": "Search local skills, max 3 summaries",
     "input_schema": {"type": "object", "properties": {
         "query": {"type": "string"},
         "data_class": {"enum": list(DATA_CLASSES)},
         "trusted_only": {"type": "boolean"}}, "required": ["query"]}},
    {"name": "skill_get", "description": "Get one skill manifest and bounded excerpt",
     "input_schema": {"type": "object", "properties": {
         "id": {"type": "string"}}, "required": ["id"]}},
    {"name": "skill_audit", "description": "Audit local skill registry risks",
     "input_schema": {"type": "object", "properties": {}}},
]


def schema_tokens() -> int:
    return (len(json.dumps(TOOL_SCHEMAS)) + 3) // 4


def grep_baseline(manifests: list[SkillManifest], query: str,
                  limit: int = 3) -> list[str]:
    terms = query.lower().split()
    scored = []
    for m in manifests:
        hay = f"{m.name} {m.description} {' '.join(m.tags)}".lower()
        scored.append((sum(t in hay for t in terms), m.id))
    return [sid for score, sid in sorted(scored, reverse=True)
            if score > 0][:limit]


def evaluate(registry: SkillRegistry, cases: list[tuple[str, set[str]]]) -> dict[str, Any]:
    def metrics(rankings: list[list[str]]) -> dict[str, float]:
        recall = precision = 0.0
        for (_, relevant), got in zip(cases, rankings):
            hit = len(relevant & set(got))
            recall += hit / max(len(relevant), 1)
            precision += hit / max(len(got), 1)
        n = max(len(cases), 1)
        return {"recall_at_3": round(recall / n, 4),
                "precision_at_3": round(precision / n, 4)}
    manifests = list(registry.manifests.values())
    return {
        "fts5": metrics([[r["id"] for r in registry.search(q)]
                         for q, _ in cases]),
        "grep": metrics([grep_baseline(manifests, q) for q, _ in cases]),
        "cases": len(cases), "schema_tokens_approx": schema_tokens(),
    }
