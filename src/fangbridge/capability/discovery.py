"""Discovery-router 3 stadi sopra MVP FTS5 (doc 86 §Discovery progressivo).

Deterministico, niente vector DB/embedding/LLM-router:

1. **Alta recall**: FTS5 su (id, alias, descrizione, tag/trigger keywords) +
   overlap di tag come tiebreak; candidate ampio ma economico.
2. **Rerank strutturale**: regole/grafo leggero (dipendenza su categoria A-G,
   profilo, evidenza outcome, side-effect, alias esatto). Nessuna tassonomia
   LLM non deterministica.
3. **Assemblaggio token-budgeted**: tier (chosen) entro budget, deferred per
   fuori budget, blocked per policy/privilegio, con spiegazione strutturata
   scelto/escluso/bloccato.

La selezione NON concede permessi: il gate di ammissione resta separato
(``capability.policy``). I privilegiati non sono mai auto-ammessi.
"""
from __future__ import annotations

import re
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass

from fangbridge.capability.contract import CapabilityCard, ScopeLevel
from fangbridge.capability.registry import CardRegistry

_TOKEN_RE = re.compile(r"[a-z0-9_]+")

# Rerank: profilo prioritario per dominio (regole deterministiche).
_CATEGORY_RANK = {"A": 3, "B": 3, "C": 3, "E": 2, "D": -10}
_PROFILE_BOOST = {"coding": 2, "memoria": 2, "web": 2}


def _query_terms(query: str) -> list[str]:
    return [t for t in _TOKEN_RE.findall(query.lower()) if len(t) > 2]


@dataclass(frozen=True, slots=True)
class RankedCandidate:
    card: CapabilityCard
    score: float
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DiscoveryResult:
    """Risultato con spiegazione strutturata scelto/escluso/bloccato."""

    query: str
    chosen: tuple[CapabilityCard, ...]
    deferred: tuple[CapabilityCard, ...]
    blocked: tuple[tuple[CapabilityCard, str], ...]
    schema_tokens: int
    budget_tokens: int
    latency_ms: dict[str, float]
    explanation: tuple[str, ...]

    @property
    def chosen_ids(self) -> tuple[str, ...]:
        return tuple(c.id for c in self.chosen)

    @property
    def recall_set_ids(self) -> tuple[str, ...]:
        return tuple(c.id for c in (self.chosen + self.deferred))


class CapabilityIndex:
    """FTS5 in-memory + rerank regole + assembler token-budgeted."""

    def __init__(self, registry: CardRegistry,
                 clock: Callable[[], float] = time.perf_counter) -> None:
        self._registry = registry
        self._cards = {c.id: c for c in registry.cards.values()}
        self._clock = clock
        self._db = sqlite3.connect(":memory:")
        self._db.execute(
            "CREATE VIRTUAL TABLE cap USING fts5(id, server, description, tags)")
        rows = [
            (c.id, " ".join(c.aliases), c.description, " ".join(c.trigger.keywords))
            for c in registry.cards.values()
        ]
        self._db.executemany("INSERT INTO cap VALUES (?,?,?,?)", rows)

    # ── stadio 1: alta recall ──
    def _recall(self, query: str, limit: int = 30) -> list[CapabilityCard]:
        terms = _query_terms(query)
        if not terms:
            return []
        match = " OR ".join(f'"{t}"' for t in terms)
        try:
            rows = self._db.execute(
                "SELECT id FROM cap WHERE cap MATCH ? ORDER BY rank LIMIT ?",
                (match, limit),
            ).fetchall()
        except sqlite3.OperationalError:
            return []
        return [self._cards[r[0]] for r in rows if r[0] in self._cards]

    # ── stadio 2: rerank strutturale ──
    def _rerank(self, query: str, candidates: list[CapabilityCard]) -> list[RankedCandidate]:
        terms = set(_query_terms(query))
        ranked: list[RankedCandidate] = []
        for card in candidates:
            score = 0.0
            reasons: list[str] = []
            # alias/namespace esatto
            for a in card.aliases:
                if a and a.lower() in query.lower():
                    score += 8.0
                    reasons.append("alias_exact")
                    break
            # overlap tag/trigger
            overlap = len(terms & set(card.trigger.keywords))
            score += 1.5 * overlap
            if overlap:
                reasons.append(f"tag_overlap={overlap}")
            # categoria A-G
            cat_rank = _CATEGORY_RANK.get(card.trigger.category, 0)
            score += cat_rank
            if cat_rank > 0:
                reasons.append(f"category={card.trigger.category}")
            # profilo
            score += _PROFILE_BOOST.get(card.trigger.profile, 0)
            # evidenza outcome
            if card.evidence.success > 0:
                score += 1.0
                reasons.append("evidence_ok")
            if card.evidence.failure > 0:
                score -= 0.5
            # side-effect penalizza leggermente (preferire read-only)
            if card.policy.side_effect:
                score -= 0.5
            # privilegiati: mai auto-ammessi (il gate blocca comunque)
            if card.policy.privileged:
                score -= 50.0
                reasons.append("privileged")
            ranked.append(RankedCandidate(card, round(score, 3), tuple(reasons)))
        ranked.sort(key=lambda r: (-r.score, r.card.id))
        return ranked

    # ── stadio 3: assemblaggio token-budgeted ──
    def _assemble(
        self,
        query: str,
        ranked: list[RankedCandidate],
        budget_tokens: int,
    ) -> DiscoveryResult:
        chosen: list[CapabilityCard] = []
        deferred: list[CapabilityCard] = []
        blocked: list[tuple[CapabilityCard, str]] = []
        total = 0
        expl: list[str] = []
        for rc in ranked:
            card = rc.card
            if card.policy.privileged or card.policy.min_scope is ScopeLevel.SESSION:
                blocked.append((card, "privileged/opt-in: mai auto-ammesso"))
                continue
            if total + card.io.tokens > budget_tokens:
                deferred.append(card)
                continue
            chosen.append(card)
            total += card.io.tokens
            expl.append(
                f"scelto {card.id} (score={rc.score}, "
                f"reason={','.join(rc.reasons) or 'recall'}, tokens={card.io.tokens})")
        for c in deferred:
            expl.append(f"escluso {c.id} (fuori budget: schema {c.io.tokens} token)")
        for c, why in blocked:
            expl.append(f"bloccato {c.id} ({why})")
        return DiscoveryResult(
            query=query,
            chosen=tuple(chosen),
            deferred=tuple(deferred),
            blocked=tuple(blocked),
            schema_tokens=total,
            budget_tokens=budget_tokens,
            latency_ms={},
            explanation=tuple(expl),
        )

    def discover(self, query: str, budget_tokens: int = 5000) -> DiscoveryResult:
        t = self._clock()
        candidates = self._recall(query)
        t1 = self._clock()
        ranked = self._rerank(query, candidates)
        t2 = self._clock()
        result = self._assemble(query, ranked, budget_tokens)
        t3 = self._clock()
        lat = {
            "recall_ms": round((t1 - t) * 1000, 3),
            "rerank_ms": round((t2 - t1) * 1000, 3),
            "assemble_ms": round((t3 - t2) * 1000, 3),
            "total_ms": round((t3 - t) * 1000, 3),
        }
        return DiscoveryResult(
            query=result.query,
            chosen=result.chosen,
            deferred=result.deferred,
            blocked=result.blocked,
            schema_tokens=result.schema_tokens,
            budget_tokens=result.budget_tokens,
            latency_ms=lat,
            explanation=result.explanation,
        )

    def recall_top_k(self, query: str, k: int = 10) -> list[CapabilityCard]:
        """Recall puro (stadio 1) per la metrica recall@k dell'eval."""
        return self._recall(query, limit=k * 3)[:k]

    def rank(self, query: str, k: int = 10) -> list[CapabilityCard]:
        """Ranking stadio 1+2 (FTS5 + rerank strutturale/tag), senza assembly.

        Usato dal benchmark retrieval (Fase 53) per misurare recall@k della
        pipeline attuale senza i filtri di budget/policy dell'assemblaggio.
        """
        candidates = self._recall(query, limit=max(k * 3, 30))
        ranked = self._rerank(query, candidates)
        return [rc.card for rc in ranked[:k]]


def discovery_pipeline(
    registry: CardRegistry,
    query: str,
    budget_tokens: int = 5000,
) -> DiscoveryResult:
    """Pipeline 3 stadi su un registry (funzione di comodo per l'eval)."""
    index = CapabilityIndex(registry)
    return index.discover(query, budget_tokens)
