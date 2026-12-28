"""Capability discovery MVP offline deterministico (Sprint 1, report 80).

Catalogo MCP -> Capability Card -> FTS5/tag -> rerank regole ->
token-budget assembler. Nessun wiring runtime, nessun daemon, nessuna
embedding: la selezione non concede permessi (admission gate L1 resta
separato) e i server privilegiati/esclusi non sono mai auto-ammessi.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
NEVER_AUTO_PROFILES = frozenset({"privilegiato", "escluso"})
NEVER_AUTO_STATUS = frozenset({"excluded", "deprecated"})


@dataclass(frozen=True)
class CapabilityCard:
    """Card canonica minima derivata dal catalogo MCP."""

    id: str
    kind: str
    server: str
    description: str
    tags: tuple[str, ...]
    scope: str
    risk_class: str
    schema_tokens: int
    profile_hints: tuple[str, ...]
    source_hash: str
    enabled: bool


@dataclass(frozen=True)
class Selection:
    """Risultato assembler con spiegazione strutturata."""

    cards: tuple[CapabilityCard, ...]
    schema_tokens: int
    budget_tokens: int
    excluded_privileged: int
    explanation: str


def _tags(server: str, note: str, profile: str) -> tuple[str, ...]:
    words = set(_TOKEN_RE.findall(f"{server} {note} {profile}".lower()))
    return tuple(sorted(w for w in words if len(w) > 2))


def cards_from_catalog(catalog: dict[str, Any]) -> list[CapabilityCard]:
    """Genera card dal catalogo; schema_tokens stimato da nome+nota.

    La stima e' volutamente conservativa e sostituibile con misura reale
    degli schema tool quando disponibile: il gate usa il budget, non la
    precisione della stima.
    """
    servers = catalog.get("servers", {})
    cards: list[CapabilityCard] = []
    for name, cfg in sorted(servers.items()):
        if not isinstance(cfg, dict):
            continue
        note = str(cfg.get("_note") or "")
        profile = str(cfg.get("_profile") or "")
        status = str(cfg.get("_status") or "")
        digest = hashlib.sha256(
            json.dumps(cfg, sort_keys=True, default=str).encode()
        ).hexdigest()[:16]
        cards.append(
            CapabilityCard(
                id=f"mcp.{name}",
                kind="mcp",
                server=name,
                description=note,
                tags=_tags(name, note, profile),
                scope="global",
                risk_class=profile or "unknown",
                schema_tokens=max(80, (len(name) + len(note)) // 3),
                profile_hints=(profile,) if profile else (),
                source_hash=digest,
                enabled=status not in NEVER_AUTO_STATUS
                and profile not in NEVER_AUTO_PROFILES,
            )
        )
    return cards


def load_cards(path: Path) -> list[CapabilityCard]:
    """Carica card da mcp-catalog.json."""
    return cards_from_catalog(json.loads(path.read_text(encoding="utf-8")))


class CapabilityIndex:
    """Indice FTS5 in-memory: zero daemon, RAM proporzionale al catalogo."""

    def __init__(self, cards: list[CapabilityCard]) -> None:
        self._cards = {c.id: c for c in cards}
        self._db = sqlite3.connect(":memory:")
        self._db.execute(
            "CREATE VIRTUAL TABLE cap USING fts5(id, server, description, tags)"
        )
        self._db.executemany(
            "INSERT INTO cap VALUES (?,?,?,?)",
            [
                (c.id, c.server, c.description, " ".join(c.tags))
                for c in cards
                if c.enabled
            ],
        )

    def search(self, query: str, limit: int = 10) -> list[CapabilityCard]:
        """Retrieval deterministico FTS5 + rerank regole (tag overlap)."""
        terms = [t for t in _TOKEN_RE.findall(query.lower()) if len(t) > 2]
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        rows = self._db.execute(
            "SELECT id FROM cap WHERE cap MATCH ? ORDER BY rank LIMIT ?",
            (match, limit * 3),
        ).fetchall()
        found = [self._cards[r[0]] for r in rows if r[0] in self._cards]
        term_set = set(terms)
        found.sort(
            key=lambda c: (
                -len(term_set & set(c.tags)),
                c.schema_tokens,
                c.id,
            )
        )
        return found[:limit]

    def assemble(
        self, query: str, budget_tokens: int = 5000, limit: int = 10
    ) -> Selection:
        """Seleziona set minimo entro budget; mai allargare in silenzio."""
        candidates = self.search(query, limit=limit)
        chosen: list[CapabilityCard] = []
        total = 0
        for card in candidates:
            if total + card.schema_tokens > budget_tokens:
                continue
            chosen.append(card)
            total += card.schema_tokens
        privileged = sum(1 for c in self._cards.values() if not c.enabled)
        return Selection(
            cards=tuple(chosen),
            schema_tokens=total,
            budget_tokens=budget_tokens,
            excluded_privileged=privileged,
            explanation=(
                f"query={query!r} candidates={len(candidates)} "
                f"chosen={len(chosen)} schema_tokens={total}/{budget_tokens}"
            ),
        )
