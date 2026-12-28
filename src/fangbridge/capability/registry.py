"""Registry adapter (doc 86 §registry-hub): genera card dal catalogo esistente.

Fonti (nessuna registrazione nuova, nessun path di rete):
- ``mcp-catalog.json`` (119 voci, profili `_profile`, status `_status`, contract
  test `_contract_test`, real tool test `_real_tool_test`, esclusioni `_excluded`).
- ``docs/classifica-99-server.csv`` (categoria A-G).
- ``config/free-pool.capabilities.json`` (card provider Fase 51).
- Sub-agenti nativi CodeWhale/Fleet (definizione statica, tipo subagent).

Dedup canonical/alias: id canonico ``<dominio>.<capacita>``; gli alias MCP
restano nel campo ``aliases``. Esclusioni (F/G, `_status` excluded/deprecated,
profilo escluso) finiscono nel registro scarti, non nel registry.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path
from typing import Any

from fangbridge.capability.contract import (
    CapabilityCard,
    CardKind,
    DataClass,
    Evidence,
    IoSchema,
    PolicyHint,
    RiskClass,
    ScopeLevel,
    Trigger,
    validate_card,
)

# ── matrice policy unica (card + categoria) ────────────────────────────────
# Fonte unica dei hint: la discovery (selezione) e l'admission gate (esecuzione)
# leggono gli stessi valori. D mai core/auto (privileged=True).
_CATEGORY_POLICY: dict[str, dict[str, Any]] = {
    "A": {"risk": RiskClass.LOW, "side_effect": False, "min_scope": ScopeLevel.SHARED,
          "data_class": DataClass.PUBLIC, "privileged": False},
    "B": {"risk": RiskClass.LOW, "side_effect": False, "min_scope": ScopeLevel.SHARED,
          "data_class": DataClass.PUBLIC, "privileged": False},
    "C": {"risk": RiskClass.MEDIUM, "side_effect": False, "min_scope": ScopeLevel.SHARED,
          "data_class": DataClass.PUBLIC, "privileged": False},
    "D": {"risk": RiskClass.HIGH, "side_effect": True, "min_scope": ScopeLevel.SESSION,
          "data_class": DataClass.INTERNAL, "privileged": True},
    "E": {"risk": RiskClass.MEDIUM, "side_effect": False, "min_scope": ScopeLevel.PROJECT,
          "data_class": DataClass.PUBLIC, "privileged": False},
    # F/G non producono card: vanno nel registro scarti.
}

# Servizi categoria A con scrittura/processi: side_effect=True deterministico.
_A_WRITE = frozenset({
    "fangbridge-os", "fangbridge-sandbox", "fangbridge-export",
    "fangbridge-hotreload", "fangbridge-snapshot", "fangbridge-logging",
    "fangbridge-auto-debug", "fangbridge-doc-converter", "fangbridge-compose",
})

# Profilo -> categoria quando il server non è in classifica-99 CSV.
_PROFILE_CATEGORY = {
    "coding": "A", "memoria": "B", "web": "C", "privilegiato": "D",
    "nicchia": "E", "matematica": "A", "telefono": "D", "sperimentale": "E",
    "escluso": "F",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True, slots=True)
class Scarto:
    """Voce del registro scarti (escluso dal registry, motivo tracciato)."""

    id: str
    reason: str
    source: str = ""


@dataclass(frozen=True, slots=True)
class CardRegistry:
    """Registry immutabile: card per id canonico + mappa alias + scarti."""

    cards: dict[str, CapabilityCard] = field(default_factory=dict)
    aliases: dict[str, str] = field(default_factory=dict)   # alias -> id canonico
    scarti: tuple[Scarto, ...] = ()

    def get(self, id_or_alias: str) -> CapabilityCard | None:
        canon = self.aliases.get(id_or_alias, id_or_alias)
        return self.cards.get(canon)

    def by_id(self, id_: str) -> CapabilityCard | None:
        return self.cards.get(id_)

    @property
    def auto_enabled(self) -> list[CapabilityCard]:
        return [c for c in self.cards.values() if c.enabled]

    def __len__(self) -> int:
        return len(self.cards)


# ── helpers deterministici ─────────────────────────────────────────────────
def _digest(*parts: object) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(repr(p).encode("utf-8", "replace"))
    return h.hexdigest()[:16]


def _tokens(*texts: str) -> tuple[str, ...]:
    seen: set[str] = set()
    out: list[str] = []
    for t in texts:
        for w in _TOKEN_RE.findall(t.lower()):
            if len(w) > 2 and w not in seen:
                seen.add(w)
                out.append(w)
    return tuple(sorted(out))


def _estimate_schema_tokens(description: str, tools: int) -> int:
    """Stima determinista dei token dello schema (gate p95 <= 5k)."""
    base = 40 + 16 * max(0, tools)
    # descrizione lunga -> schema più ricco; capped per tenere lo schema snello.
    base += min(120, len(description) // 6)
    return base


# ── builder ────────────────────────────────────────────────────────────────
def build_registry(
    catalog: dict[str, Any],
    classifica: dict[str, str] | None = None,
    provider_cards: dict[str, Any] | None = None,
) -> CardRegistry:
    """Costruisce il registry dalle fonti; idempotente e deterministico.

    :param catalog: contenuto di ``mcp-catalog.json`` (chiave ``servers``).
    :param classifica: mappa ``server -> categoria`` (A-G) dalla CSV.
    :param provider_cards: contenuto di ``config/free-pool.capabilities.json``.
    """
    classifica = classifica or {}
    cards: dict[str, CapabilityCard] = {}
    aliases: dict[str, str] = {}
    scarti: list[Scarto] = []

    servers = catalog.get("servers", catalog)
    for name in sorted(servers):
        cfg = servers[name]
        if not isinstance(cfg, dict):
            continue
        entry = _server_entry(name, cfg, classifica)
        if isinstance(entry, Scarto):
            scarti.append(entry)
            continue
        validate_card(entry)
        cards[entry.id] = entry
        aliases[name] = entry.id

    # ── provider Fase 51 (card tipizzate da free-pool.capabilities.json) ──
    for pcard in (provider_cards or {}).get("cards", []):
        if not isinstance(pcard, dict):
            continue
        entry = _provider_entry(pcard)
        if isinstance(entry, Scarto):
            scarti.append(entry)
            continue
        validate_card(entry)
        cards[entry.id] = entry
        if pcard.get("server"):
            aliases[str(pcard["server"])] = entry.id

    # ── sub-agenti nativi CodeWhale/Fleet (tipo agente) ──
    for scard in _SUBAGENT_CARDS:
        validate_card(scard)
        cards[scard.id] = scard
        for a in scard.aliases:
            aliases[a] = scard.id

    return CardRegistry(cards=cards, aliases=aliases, scarti=tuple(scarti))


def _server_entry(
    name: str, cfg: dict[str, Any], classifica: dict[str, str]
) -> CapabilityCard | Scarto:
    """Card per un server del catalogo, oppure Scarto se escluso."""
    profile = str(cfg.get("_profile") or "")
    status = str(cfg.get("_status") or "")
    category = classifica.get(name) or _PROFILE_CATEGORY.get(profile, "")
    reason = _server_exclusion_reason(
        category, status, profile, str(cfg.get("_exclude_reason") or "")
    )
    if reason is not None:
        return Scarto(id=name, reason=reason, source="catalogo")
    return _server_card(name, cfg, profile, status, category)


def _server_exclusion_reason(
    category: str, status: str, profile: str, reason_excluded: str
) -> str | None:
    """Motivo di esclusione per un server del catalogo, o None se incluso."""
    if category in ("F", "G") or status in ("excluded", "deprecated") or profile == "escluso":
        return reason_excluded or (
            f"categoria {category}" if category in ("F", "G")
            else f"status={status}" if status else f"profilo={profile}")
    return None


def _server_evidence(cfg: dict[str, Any]) -> tuple[int, float | None, str, int, str]:
    """Evidenza (success, latency, verified, tools, note) da contract/real test."""
    contract = cfg.get("_contract_test") or {}
    real = cfg.get("_real_tool_test") or {}
    ct_ok = isinstance(contract, dict) and contract.get("result") == "pass"
    rt_ok = isinstance(real, dict) and bool(real.get("ok"))
    success = int(ct_ok) + int(rt_ok)
    latency = real.get("latency_ms") if isinstance(real, dict) else None
    verified = ""
    if isinstance(contract, dict):
        verified = str(contract.get("date") or "")
    if not verified and isinstance(real, dict):
        verified = str(real.get("date") or "")

    note = str(cfg.get("_note") or "")
    tools = 0
    if isinstance(contract, dict) and isinstance(contract.get("tools"), int):
        tools = contract["tools"]
    elif note:
        tools = min(8, len(_TOKEN_RE.findall(note)) // 2)
    return success, latency, verified, tools, note


def _server_card(
    name: str, cfg: dict[str, Any], profile: str, status: str, category: str
) -> CapabilityCard:
    """Costruisce la CapabilityCard per un server del catalogo (già incluso)."""
    pol = _CATEGORY_POLICY.get(category, _CATEGORY_POLICY["A"])
    side_effect = bool(pol["side_effect"]) or name in _A_WRITE
    success, latency, verified, tools, note = _server_evidence(cfg)

    description = note or name
    domain = _canon_domain(profile, category)
    cid = f"{domain}.{name}"
    return CapabilityCard(
        id=cid,
        kind=CardKind.MCP,
        aliases=(name,),
        description=description,
        io=IoSchema(
            inputs=("query:string",),
            outputs=("result:object",),
            tokens=_estimate_schema_tokens(description, tools),
        ),
        evidence=Evidence(
            success=success,
            failure=int(success == 0 and status != "active"),
            latency_ms_p50=int(latency) if isinstance(latency, (int, float)) else None,
            cost="free",
            failure_modes=(),
            verified_on=verified,
        ),
        policy=PolicyHint(
            risk=pol["risk"],
            side_effect=side_effect,
            min_scope=pol["min_scope"],
            data_class=pol["data_class"],
            privileged=bool(pol["privileged"]),
        ),
        trigger=Trigger(
            keywords=_tokens(name, note, profile, category),
            category=category,
            profile=profile,
        ),
        source="catalogo",
        source_hash=_digest("catalog", name, cfg),
    )


def _provider_entry(pcard: dict[str, Any]) -> CapabilityCard | Scarto:
    """Card per una voce provider, oppure Scarto se l'id non è valido."""
    pid = str(pcard.get("id") or "")
    if not pid or "." not in pid:
        return Scarto(id=pid or "(provider)", reason="id provider invalido",
                      source="provider")
    kind = CardKind.MCP if pcard.get("kind") == "mcp_server" else CardKind.PROVIDER
    dc = DataClass(str(pcard.get("data_class") or "public"))
    privileged = kind is not CardKind.PROVIDER and dc is not DataClass.PUBLIC
    note = str(pcard.get("policy_hint") or "")
    return CapabilityCard(
        id=pid,
        kind=kind,
        aliases=(str(pcard.get("server") or ""),) if pcard.get("server") else (),
        description=str(pcard.get("policy_hint") or pid),
        io=IoSchema(
            inputs=("messages:array",),
            outputs=("text:string",),
            tokens=120,
        ),
        evidence=Evidence(
            success=1 if pcard.get("contract_test_evidence") else 0,
            failure=0,
            latency_ms_p50=None,
            cost="free",
            failure_modes=(),
            verified_on=str(pcard.get("verified_on") or ""),
        ),
        policy=PolicyHint(
            risk=RiskClass.MEDIUM,
            side_effect=kind is not CardKind.MCP,
            min_scope=ScopeLevel.PROJECT,
            data_class=dc,
            privileged=privileged,
        ),
        trigger=Trigger(
            keywords=_tokens(pid, note, str(pcard.get("alias") or "")),
            category="",
            profile="web" if pcard.get("kind") == "mcp_server" else "free-pool",
        ),
        source="provider",
        source_hash=_digest("provider", pid, pcard),
    )


def _canon_domain(profile: str, category: str) -> str:
    if profile:
        return profile
    return {"A": "coding", "B": "memoria", "C": "web",
            "D": "privilegiato", "E": "nicchia"}.get(category, "native")


# ── sub-agenti nativi (doc 86 §Orchestratore e sub-agenti) ─────────────────
def _subagent(name: str, domain: str, description: str, aliases: tuple[str, ...]) -> CapabilityCard:
    cid = f"{domain}.{name}"
    return CapabilityCard(
        id=cid,
        kind=CardKind.SUBAGENT,
        aliases=aliases,
        description=description,
        io=IoSchema(inputs=("task:string",), outputs=("report:object",), tokens=90),
        evidence=Evidence(success=0, failure=0, cost="free", verified_on=""),
        policy=PolicyHint(risk=RiskClass.LOW, side_effect=False,
                          min_scope=ScopeLevel.SHARED, data_class=DataClass.PUBLIC,
                          privileged=False),
        trigger=Trigger(keywords=_tokens(name, description, domain),
                        category="", profile="subagent"),
        source="subagent",
        source_hash=_digest("subagent", name),
    )


_SUBAGENT_CARDS: tuple[CapabilityCard, ...] = (
    _subagent("codewhale", "agent", "CodeWhale esecutore locale (deepseek-v4-pro, full-access)",
              ("codewhale",)),
    _subagent("fleet-explore", "agent", "Fleet explorer read-only (sondaggio codice)",
              ("fleet-explore", "explore")),
    _subagent("fleet-implement", "agent", "Fleet implement (modifica scoped)",
              ("fleet-implement", "implement")),
    _subagent("fleet-review", "agent", "Fleet reviewer (revisione diff/design)",
              ("fleet-review", "review")),
)


# ── caricamento da file (path come dati, non comportamento) ────────────────
def load_classifica_csv(text: str) -> dict[str, str]:
    """Mappa server -> categoria (prima lettera A-G) dalla CSV."""
    out: dict[str, str] = {}
    for row in csv.DictReader(StringIO(text)):
        server = (row.get("server") or "").strip()
        categoria = (row.get("categoria") or "").strip()
        if server and categoria:
            letter = categoria[0].upper()
            if letter in "ABCDEFG":
                out[server] = letter
    return out


def build_registry_from_files(
    catalog_path: str | Path,
    classifica_path: str | Path | None = None,
    provider_path: str | Path | None = None,
) -> CardRegistry:
    catalog = json.loads(Path(catalog_path).read_text(encoding="utf-8"))
    classifica: dict[str, str] = {}
    if classifica_path and Path(classifica_path).exists():
        classifica = load_classifica_csv(Path(classifica_path).read_text(encoding="utf-8"))
    provider: dict[str, Any] = {}
    if provider_path and Path(provider_path).exists():
        provider = json.loads(Path(provider_path).read_text(encoding="utf-8"))
    return build_registry(catalog, classifica, provider)
