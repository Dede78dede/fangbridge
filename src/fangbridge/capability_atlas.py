"""Fasi168-172 — Capability Atlas + broker unico FangBridge.

CodeWhale non carica tutto in contesto: interroga Atlas, riceve card
compatte e attiva una capability alla volta. Fonti vive: tool-catalog,
component-state, mcp.json/mcp-catalog/profili (locale o esempi
sanitizzati), skill metadata, free-pool/budget provider.

Regole non negoziabili:
- shadow/opt-in attivabili solo su richiesta esplicita operator, per task
  salvo scope=session dichiarato; nessuna promozione a default/live.
- SECRET mai web/free/skill terze; segreti usati dai processi, mai valori.
- MCP aggiuntivi: profilo + restart assistito. Attach mid-session non
  dimostrato CodeWhale 0.10.5 (`mcp connect` non si attacca alla sessione).
- Full-access esplicito/configurabile: riduce attrito locale, non cambia
  stato capability ne' espone segreti.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import tomllib
from collections import Counter
from pathlib import Path
from typing import Any

from fangbridge.cohesion_check import resolve_mcp_file, resolve_profiles_dir
from fangbridge.discoverability import data_allowed, load_catalog
from fangbridge.lazy_executor import ALLOWLIST
from fangbridge.lazy_executor import execute as executor_execute
from fangbridge.lazy_integration import capability_card, partition
from fangbridge.p2_card_skill import enrich_card_v2, outcome_stats
from fangbridge.skill_registry import scan_roots

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "capability-atlas.toml"
DEFAULT_STATE = Path.home() / ".local/state/fangbridge/capability-atlas/session.json"
DEFAULT_CACHE = (Path.home() / ".local/state/fangbridge/capability-atlas"
                 / "atlas-search-cache.json")
DATA_CLASSES = ("public", "internal", "secret")
STATES = ("live", "shadow", "opt_in", "blocked", "excluded")
CORE_MCP = ("codebase-memory", "Engram", "fangbridge-contract")

# Dispatch sicuro broker: argv fissi, niente shell, niente comando catalogo
# interpretato. {query}/{arg} sono singoli argv validati dai wrapper stessi.
SAFE_USE: dict[str, list[str]] = {
    "capability-atlas": ["scripts/fang-capability", "status"],
    "discoverability": ["scripts/fang-discover", "route", "{query}",
                        "--data-class", "{data_class}"],
    "skill-registry": ["scripts/fang-skill-registry", "search", "{query}"],
    "cohesion-check": ["scripts/fang-cohesion-check"],
    "observability": ["scripts/fang-observability", "--days", "14"],
    "wolfram-public": ["scripts/fang-math", "wolfram", "alpha", "{query}",
                       "--data-class", "public"],
    "sympy-local": ["scripts/fang-math", "sympy", "simplify", "{query}",
                    "--data-class", "{data_class}"],
    "axle-lean": ["scripts/fang-math", "axle", "check", "{query}",
                  "--data-class", "public"],
    "aci-feedback": ["scripts/fang-aci-plan-git", "search", "{query}"],
    "git-proposal": ["scripts/fang-aci-plan-git", "git-proposal"],
    "plan-act-structured": ["scripts/fang-aci-plan-git", "plan-template",
                            "--title", "{query}"],
    "dsh-launcher-headless": ["scripts/fang-dsh-shadow", "plan"],
    "lazy-integration": ["scripts/fang-lazy-select", "self-model"],
    "ram-manager": ["scripts/fang-ram-manager", "status"],
    "lazy-executor": ["scripts/fang-lazy-executor", "status"],
    "sandbox-quota": ["scripts/fang-quota-plan", "quota",
                      "--data-class", "{data_class}"],
    "gap-check": ["scripts/fang-gap-check"],
    "launcher-dashboard": ["scripts/fangbridge-launcher", "--dashboard-json"],
}


def load_config(root: Path = ROOT) -> dict[str, Any]:
    path = root / "config" / "capability-atlas.toml"
    cfg: dict[str, Any] = {}
    if path.exists():
        cfg = tomllib.loads(path.read_text(encoding="utf-8"))
    atlas = cfg.get("atlas", {})
    full = cfg.get("full_access", {})
    return {
        "activation_scope_default": atlas.get("activation_scope_default", "task"),
        "session_scope_phrase": atlas.get(
            "session_scope_phrase", "per questa sessione"),
        "index_max_chars": int(atlas.get("index_max_chars", 3600)),
        "card_max_chars": int(atlas.get("card_max_chars", 1400)),
        "full_access_default_profile": full.get("default_profile", "controllato"),
        "full_access_explicit": bool(full.get("explicit_only", True)),
        "secret_web": "deny",
        "shadow_promotion": "never_automatic",
    }


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _state_path(state_path: Path | str | None = None) -> Path:
    if state_path:
        return Path(state_path).expanduser()
    env = os.environ.get("FANGBRIDGE_ATLAS_STATE")
    return Path(env).expanduser() if env else DEFAULT_STATE


def load_session(state_path: Path | str | None = None) -> dict[str, Any]:
    path = _state_path(state_path)
    data = _read_json(path, {})
    if not isinstance(data, dict):
        data = {}
    return {
        "schema": "fangbridge.capability-atlas-session/1",
        "activations": data.get("activations", []),
        "full_access": bool(data.get("full_access", False)),
        "full_access_scope": data.get("full_access_scope", "task"),
        "mcp_checkpoint": data.get("mcp_checkpoint"),
        "updated_at": data.get("updated_at"),
    }


def save_session(session: dict[str, Any],
                 state_path: Path | str | None = None) -> Path:
    path = _state_path(state_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        os.chmod(path.parent, 0o700)
    session = dict(session)
    session["updated_at"] = int(time.time())
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(session, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(path)
    os.chmod(path, 0o600)
    return path


def _skill_roots(root: Path,
                 skill_roots: list[Path] | None = None) -> list[Path]:
    if skill_roots is not None:
        return skill_roots
    roots = [root / "skills"]
    codewhale = Path.home() / ".codewhale" / "skills"
    if codewhale.exists() and codewhale not in roots:
        roots.append(codewhale)
    return roots


def _mechanism(card: dict[str, Any]) -> str:
    state, kind = card.get("state"), card.get("kind")
    if card.get("id") in ("codebase-memory", "engram-core",
                          "fangbridge-contract"):
        return "already_live_core_lite"
    if state in ("blocked", "excluded"):
        return "blocked_explain_fallback"
    by_kind = {"mcp-profile": "mcp_profile_restart",
               "profile": "mcp_profile_restart",
               "mcp": "mcp_profile_restart_or_direct_call",
               "skill": "load_single_skill", "provider": "provider_route"}
    if kind in by_kind:
        return by_kind[str(kind)]
    if card.get("id") in ALLOWLIST:
        return "lazy_executor_one_shot"
    if card.get("id") in SAFE_USE:
        return "broker_safe_one_shot"
    return {"shadow": "shadow_plan_eval_only",
            "opt_in": "opt_in_explicit_command"}.get(
                str(state), "live_on_demand")


def _enrich(card: dict[str, Any]) -> dict[str, Any]:
    card = dict(card)
    card.setdefault("name", card.get("id"))
    card["mechanism"] = _mechanism(card)
    card["restart_required"] = card["mechanism"].startswith("mcp_profile")
    card["activation_scope_default"] = "task"
    card["promotion"] = "never_automatic; outcome+gate operator"
    if card["mechanism"] == "already_live_core_lite":
        card["activate_command"] = "gia attivo core-lite"
        card["deactivate_command"] = "non disattivare core-lite in sessione"
    elif card["mechanism"] == "mcp_profile_restart":
        profile = str(card.get("profile") or card.get("id", "")).removeprefix(
            "profile-")
        card["activate_command"] = (
            f"scripts/fang-capability activate {card['id']} --operator-ok "
            "--restart-ack")
        card["deactivate_command"] = (
            "scripts/fang-capability deactivate mcp-profile --operator-ok "
            "--restart-ack")
        card["profile"] = profile
    elif card["mechanism"] == "load_single_skill":
        card["activate_command"] = (
            f"scripts/fang-capability activate {card['id']} --operator-ok")
        card["deactivate_command"] = (
            f"scripts/fang-capability deactivate {card['id']}")
    elif card["mechanism"] == "blocked_explain_fallback":
        card["activate_command"] = "negato: spiega gate e fallback"
        card["deactivate_command"] = "non attivo"
    else:
        card["activate_command"] = (
            f"scripts/fang-capability activate {card['id']} --operator-ok")
        card["deactivate_command"] = (
            f"scripts/fang-capability deactivate {card['id']}")
    card = enrich_card_v2(card, outcome_stats())
    try:
        from fangbridge.capability_passport import summary as passport_summary
        ps = passport_summary(str(card.get("id") or ""))
        if ps and ps.get("known"):
            card["passport"] = ps
    except Exception:
        pass
    card.setdefault("limits", {
        "ram_mb": card.get("ram_p95_mb", card.get("ram_mb")),
        "schema_tokens": card.get("schema_tokens"),
        "cost": card.get("cost"),
        "data_classes": card.get("data_classes"),
        "gate": card.get("gate", ""),
        "timeout": card.get("timeout", "wrapper/bounded o UNKNOWN"),
    })
    return card


def _capability_cards(root: Path) -> list[dict[str, Any]]:
    cards = []
    for entry in load_catalog(root / "config" / "tool-catalog.json")["entries"]:
        card = capability_card(entry)
        card["atlas_id"] = card["id"]
        card["source"] = "config/tool-catalog.json"
        cards.append(_enrich(card))
    return cards


def _component_cards(root: Path) -> list[dict[str, Any]]:
    data = _read_json(root / "config" / "component-state.json",
                      {"components": []})
    cards = []
    for comp in data.get("components", []):
        state = comp.get("state", "blocked")
        card = {
            "id": f"component:{comp.get('id')}",
            "atlas_id": f"component:{comp.get('id')}",
            "name": comp.get("id"),
            "kind": "component",
            "state": state,
            "level": {"live": "L1", "shadow": "L2", "opt_in": "L3"}.get(
                state, "L4"),
            "when": comp.get("detail", ""),
            "command": f"scripts/fang-capability show component:{comp.get('id')}",
            "data_classes": ["public", "internal"],
            "cost": "local",
            "ram_mb": None,
            "ram_p95_mb": None,
            "schema_tokens": 0,
            "trust": "component_state_source",
            "privileges": [],
            "web_egress": False,
            "free_remote": False,
            "gate": "stato componente; attivazione tramite capability owner",
            "doc": comp.get("doc", ""),
            "last_test": f"evidence:{comp.get('doc', '')}",
            "component_owner": comp.get("id"),
            "source": "config/component-state.json",
        }
        cards.append(_enrich(card))
    return cards


def _mcp_state(name: str, status: str, runtime: dict[str, Any]) -> tuple[str, str]:
    if name in runtime:
        return "live", "L0"
    return {
        "excluded": ("excluded", "L4"), "deprecated": ("excluded", "L4"),
        "blocked": ("blocked", "L4"), "disabled": ("blocked", "L4"),
        "experimental": ("shadow", "L2"),
    }.get(status, ("opt_in", "L3"))


def _mcp_cards(root: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    catalog_path, catalog_source = resolve_mcp_file(root, "mcp-catalog.json")
    runtime_path, runtime_source = resolve_mcp_file(root, "mcp.json")
    profiles_dir, profiles_source = resolve_profiles_dir(root)
    catalog = _read_json(catalog_path, {"servers": {}}).get("servers", {})
    runtime = _read_json(runtime_path, {"servers": {}}).get("servers", {})
    profiles: dict[str, list[str]] = {}
    for path in sorted(profiles_dir.glob("*.json")):
        servers = _read_json(path, {"servers": {}}).get("servers", {})
        profiles[path.stem] = sorted(servers)
    cards: list[dict[str, Any]] = []
    for name, cfg in sorted(catalog.items()):
        cfg = cfg if isinstance(cfg, dict) else {}
        status = str(cfg.get("_status") or "configured")
        in_profiles = [p for p, names in profiles.items() if name in names]
        state, level = _mcp_state(name, status, runtime)
        env_names = sorted((cfg.get("env") or {}).keys()) \
            if isinstance(cfg.get("env"), dict) else []
        card = {
            "id": f"mcp:{name}", "atlas_id": f"mcp:{name}", "name": name,
            "kind": "mcp", "state": state, "level": level,
            "when": f"server MCP catalogo status={status}; profili={in_profiles}",
            "command": f"scripts/fang-capability show mcp:{name}",
            "data_classes": ["public", "internal"],
            "cost": "local_or_provider_unknown",
            "ram_mb": None, "ram_p95_mb": None, "schema_tokens": None,
            "trust": "mcp_catalog_curated" if in_profiles else
                     "mcp_catalog_not_in_profile",
            "privileges": ["mcp_server_process"],
            "web_egress": "unknown_until_profile_review",
            "free_remote": False,
            "gate": "profilo+restart; env solo nomi; SECRET mai web/free",
            "doc": "docs/170-capability-atlas-mcp-restart.md",
            "last_test": "catalog/profile cohesion; attach mid-session non dimostrato",
            "component_owner": "core-lite",
            "source": f"mcp-catalog:{catalog_source}",
            "mcp_status": status,
            "profiles": in_profiles,
            "runtime_connected": name in runtime,
            "env_names_only": env_names,
            "limits": {"ram_mb": None, "schema_tokens": None,
                       "cost": "unknown", "gate": "restart assistito",
                       "timeout": "CodeWhale MCP timeout/UNKNOWN"},
        }
        cards.append(_enrich(card))
    # Server runtime esterni non in catalogo (Engram/codebase-memory).
    for name in sorted(runtime):
        if f"mcp:{name}" not in {c["id"] for c in cards}:
            card = {
                "id": f"mcp:{name}", "atlas_id": f"mcp:{name}", "name": name,
                "kind": "mcp", "state": "live", "level": "L0",
                "when": "core-lite runtime connesso",
                "command": f"scripts/fang-capability show mcp:{name}",
                "data_classes": ["public", "internal", "secret"],
                "cost": "local", "ram_mb": None, "ram_p95_mb": None,
                "schema_tokens": None, "trust": "core_curated_local",
                "privileges": ["mcp_server_process"], "web_egress": False,
                "free_remote": False, "gate": "",
                "doc": "docs/170-capability-atlas-mcp-restart.md",
                "last_test": "runtime mcp.json core-lite",
                "component_owner": "core-lite",
                "source": f"mcp-runtime:{runtime_source}",
                "mcp_status": "runtime", "profiles": ["core-lite"],
                "runtime_connected": True, "env_names_only": [],
            }
            cards.append(_enrich(card))
    for profile, names in sorted(profiles.items()):
        state = "live" if profile == "core-lite" else "opt_in"
        if profile == "privilegiato":
            state = "opt_in"
        card = {
            "id": f"profile:{profile}", "atlas_id": f"profile:{profile}",
            "name": profile, "kind": "mcp-profile", "state": state,
            "level": "L0" if profile == "core-lite" else "L3",
            "when": f"profilo MCP {len(names)} server: {', '.join(names[:12])}",
            "command": f"scripts/fang-mcp-profile show {profile}",
            "data_classes": ["public", "internal"],
            "cost": "local_or_provider_unknown",
            "ram_mb": None, "ram_p95_mb": None, "schema_tokens": None,
            "trust": "profile_curated_gate_operator" if profile == "privilegiato"
                     else "profile_curated",
            "privileges": ["mcp_profile_restart"] +
                          (["privileged"] if profile == "privilegiato" else []),
            "web_egress": "depends_on_servers",
            "free_remote": False,
            "gate": "operator + restart-ack; checkpoint e ritorno core-lite",
            "doc": "docs/170-capability-atlas-mcp-restart.md",
            "last_test": "profile cohesion; attach mid-session non dimostrato",
            "component_owner": "core-lite",
            "source": f"mcp-profiles:{profiles_source}",
            "profile": profile, "servers": names, "server_count": len(names),
        }
        cards.append(_enrich(card))
    meta = {"catalog_servers": len(catalog), "runtime_servers": sorted(runtime),
            "profiles": {k: len(v) for k, v in profiles.items()},
            "sources": {"catalog": catalog_source, "runtime": runtime_source,
                        "profiles": profiles_source},
            "attach_mid_session": "not_demonstrated_codewhale_0.10.5"}
    return cards, meta


def _skill_cards(root: Path,
                 skill_roots: list[Path] | None) -> list[dict[str, Any]]:
    manifests = scan_roots(_skill_roots(root, skill_roots))
    cards = []
    for m in manifests:
        summary = m.summary()
        risky = bool(summary.get("risk_flags")) or not summary.get("trusted")
        card = {
            "id": f"skill:{m.id}", "atlas_id": f"skill:{m.id}",
            "name": m.name, "kind": "skill",
            "state": "shadow", "level": "L2",
            "when": m.description[:240],
            "command": f"scripts/fang-capability activate skill:{m.id} --operator-ok",
            "data_classes": [summary.get("data_class", "internal")],
            "cost": "local_context",
            "ram_mb": 0, "ram_p95_mb": 0,
            "schema_tokens": max(1, len(m.description) // 4),
            "trust": "trusted_local" if summary.get("trusted") else
                     "untrusted_or_risky_review",
            "privileges": summary.get("permissions", []),
            "web_egress": "network" in summary.get("permissions", []),
            "free_remote": False,
            "gate": "carica solo skill scelta; risk flag review; SECRET negato",
            "doc": "docs/169-capability-atlas-attivazione-chat.md",
            "last_test": "skill registry scan/search shadow",
            "component_owner": "skill-registry",
            "source": "skill_registry_metadata_only",
            "skill": summary,
            "risky": risky,
            "limits": {"ram_mb": 0, "schema_tokens": "body on-demand",
                       "cost": "context tokens skill scelta",
                       "gate": "risk review se untrusted",
                       "timeout": "n/a"},
        }
        cards.append(_enrich(card))
    return cards


def _provider_cards(root: Path) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    free_path = root / "config" / "free-pool.toml"
    if free_path.exists():
        cfg = tomllib.loads(free_path.read_text(encoding="utf-8"))
        for name, prov in sorted(cfg.get("providers", {}).items()):
            shadow = name in ("inferway-free", "malibu-free", "baseten-credits")
            blocked = False
            card = {
                "id": f"provider:{name}", "atlas_id": f"provider:{name}",
                "name": name, "kind": "provider",
                "state": "shadow" if shadow else "opt_in",
                "level": "L3",
                "when": f"modello {prov.get('model')} free-pool PUBLIC only",
                "command": "scripts/fang-provider-shadow status",
                "data_classes": [prov.get("max_data_class", "public")],
                "cost": "free", "ram_mb": 0, "ram_p95_mb": 0,
                "schema_tokens": 0,
                "trust": "free_remote_public_only",
                "privileges": ["network_egress_public_only"],
                "web_egress": True, "free_remote": True,
                "gate": "PUBLIC only shadow; crediti/quota; mai SECRET/INTERNAL; promozione gate operator" if shadow else
                        "PUBLIC only; quota/429; mai SECRET/INTERNAL",
                "doc": "docs/189-baseten-eval-live-shadow.md" if name == "baseten-credits" else
                       "docs/186-inferway-eval-live-shadow.md" if name == "inferway-free" else
                       "docs/187-malibu-eval-live-shadow.md" if name == "malibu-free" else
                       "docs/153-analisi-provider-modelscope-free-trial.md",
                "last_test": "free-pool config/quota dichiarata",
                "component_owner": "free-pool-maintenance",
                "source": "config/free-pool.toml",
                "provider": {"model": prov.get("model"),
                             "api_key_env_name_only": prov.get("api_key_env"),
                             "quota": prov.get("quota", {}),
                             "max_context_tokens": prov.get("max_context_tokens"),
                             "data_collection": prov.get("data_collection")},
            }
            cards.append(_enrich(card))
    budget_path = root / "config" / "budget-policy.toml"
    if budget_path.exists():
        cfg = tomllib.loads(budget_path.read_text(encoding="utf-8"))
        seen = set()
        for cls, route in sorted(cfg.get("classes", {}).items()):
            key = (route.get("provider"), route.get("model"))
            if key in seen:
                continue
            seen.add(key)
            free = str(route.get("model", "")).endswith(":free") or \
                route.get("model") == "openrouter/free"
            card = {
                "id": f"provider:{route.get('provider')}/{route.get('model')}",
                "atlas_id": f"provider:{route.get('provider')}/{route.get('model')}",
                "name": f"{route.get('provider')}/{route.get('model')}",
                "kind": "provider", "state": "live", "level": "L1",
                "when": f"route budget {cls}; reasoning {route.get('reasoning')}",
                "command": "scripts/fang-codewhale-budget plan --phase <fase>",
                "data_classes": route.get("data_classes", ["public"]),
                "cost": "free" if free else "paid",
                "ram_mb": 0, "ram_p95_mb": 0, "schema_tokens": 0,
                "trust": "budget_policy_route",
                "privileges": ["network_egress"],
                "web_egress": True, "free_remote": free,
                "gate": "peak/budget wrapper; SECRET mai free/web",
                "doc": "docs/102-fase77-budget-codewhale.md",
                "last_test": "budget policy/wrapper",
                "component_owner": "budget-policy",
                "source": "config/budget-policy.toml",
                "provider": {"class": cls, "model": route.get("model"),
                             "reasoning": route.get("reasoning"),
                             "max_turns": route.get("max_turns"),
                             "max_tool_calls": route.get("max_tool_calls")},
            }
            cards.append(_enrich(card))
    return cards


def build_atlas(root: Path = ROOT, *, include_skills: bool = True,
                skill_roots: list[Path] | None = None) -> dict[str, Any]:
    capabilities = _capability_cards(root)
    components = _component_cards(root)
    mcp, mcp_meta = _mcp_cards(root)
    skills = _skill_cards(root, skill_roots) if include_skills else []
    providers = _provider_cards(root)
    cards = capabilities + components + mcp + skills + providers
    counts = {
        "capabilities": len(capabilities),
        "components": len(components),
        "mcp_cards": len(mcp),
        "mcp_catalog_servers": mcp_meta["catalog_servers"],
        "mcp_profiles": len(mcp_meta["profiles"]),
        "skills": len(skills),
        "providers": len(providers),
        "total_cards": len(cards),
        "capability_states": dict(Counter(c["state"] for c in capabilities)),
        "all_states": dict(Counter(c["state"] for c in cards)),
        "kinds": {str(k): v for k, v in Counter(c.get("kind") for c in cards).items()},
    }
    return {
        "schema": "fangbridge.capability-atlas/1",
        "root": str(root),
        "counts": counts,
        "mcp": mcp_meta,
        "config": load_config(root),
        "cards": cards,
        "rules": [
            "indice compatto residente; card complete on-demand max3",
            "shadow/opt-in solo richiesta esplicita operator, scope task default",
            "SECRET mai web/free/skill terze; segreti processi mai valori",
            "MCP profilo+restart assistito; attach mid-session non dimostrato",
            "full-access esplicito non promuove shadow/opt-in a default",
            "blocked/excluded spiega gate e fallback, mai dispatch",
        ],
    }


def _cache_path(cache_path: Path | str | None = None) -> Path | None:
    if cache_path:
        return Path(cache_path).expanduser()
    env = os.environ.get("FANGBRIDGE_ATLAS_CACHE", "")
    if env.lower() in ("off", "none", "0"):
        return None
    return Path(env).expanduser() if env else DEFAULT_CACHE


def _stat_entry(path: Path) -> str:
    try:
        st = path.stat()
        return f"{path}|{st.st_size}|{st.st_mtime_ns}"
    except OSError:
        return f"{path}|missing"


def _collect_source_paths(root: Path, *, include_skills: bool,
                          skill_roots: list[Path] | None) -> list[Path]:
    paths: list[Path] = [root / rel for rel in (
        "config/tool-catalog.json", "config/component-state.json",
        "config/capability-atlas.toml", "config/free-pool.toml",
        "config/budget-policy.toml", "config/capability-passports.json",
        # candidati locali+esempio: creazione locale invalida anche se
        # la cache era stata costruita sugli esempi sanitizzati
        "mcp-catalog.json", "mcp.json",
        "config/examples/mcp-catalog.json", "config/examples/mcp.json",
        "mcp-profiles", "config/examples/mcp-profiles")]
    profiles_dir, _ = resolve_profiles_dir(root)
    if profiles_dir.is_dir():
        paths += sorted(profiles_dir.glob("*.json"))
    here = Path(__file__).resolve().parent
    paths += [here / name for name in (
        "capability_atlas.py", "p2_card_skill.py",
        "capability_passport.py", "skill_registry.py",
        "lazy_integration.py", "discoverability.py", "cohesion_check.py")]
    paths.append(Path.home() / ".local/state/fangbridge/outcome-ab.sqlite3")
    if include_skills:
        for skill_root in _skill_roots(root, skill_roots):
            paths.append(skill_root)
            if not skill_root.is_dir():
                continue
            for dirpath, _dirnames, filenames in os.walk(skill_root):
                # dir incluse: add/remove skill cambia mtime del padre
                paths.append(Path(dirpath))
                if "SKILL.md" in filenames:
                    paths.append(Path(dirpath) / "SKILL.md")
    return paths


def _fingerprint_entries(paths: list[Path], *,
                         include_skills: bool) -> tuple[str, list[str]]:
    entries = [_stat_entry(p) for p in paths]
    entries.append(f"date|{time.strftime('%Y-%m-%d')}")
    entries.append(f"include_skills|{include_skills}")
    entries.sort()
    return hashlib.sha256("\n".join(entries).encode()).hexdigest(), entries


def atlas_sources_fingerprint(root: Path = ROOT, *,
                              include_skills: bool = True,
                              skill_roots: list[Path] | None = None
                              ) -> tuple[str, int]:
    """Fingerprint mtime/size delle fonti Atlas (Fase216).

    Niente lettura contenuti: stat di config, MCP candidati/profili,
    dir+SKILL.md, ledger outcome, moduli card e data (freshness
    passport/decay dipendono dal giorno). mtime+size e' il contratto
    dichiarato, non hash contenuto (edit a parita' size+mtime_ns non
    rilevato). Validazione hit: stat della lista salvata in cache,
    niente walk ricorsivo (18ms -> ~5ms su local-host).
    """
    paths = _collect_source_paths(root, include_skills=include_skills,
                                  skill_roots=skill_roots)
    digest, entries = _fingerprint_entries(
        paths, include_skills=include_skills)
    return digest, len(entries)


def _slim_atlas(atlas: dict[str, Any]) -> dict[str, Any]:
    """Atlas di ricerca: summary card + doc, niente payload pesanti.

    Search/list/index/hook usano solo questi campi; show/plan/activate/
    use ricostruiscono l'Atlas completo fresco (correttezza > latenza
    per azioni occasionali). JSON pieno 1,6MB/load ~30ms, slim ~0,3MB.
    """
    slim = {k: atlas[k] for k in ("schema", "root", "counts", "mcp",
                                  "config", "rules")}
    slim["cards"] = []
    for c in atlas["cards"]:
        card = _summary(c) | {"doc": c.get("doc"),
                              "atlas_id": c.get("atlas_id")}
        # Indice ricerca precomputato: search non ricostruisce hay/id
        # lower per 600+ card a ogni query (Fase216 latenza).
        card["_hay"] = " ".join(str(card.get(k, "")) for k in (
            "id", "name", "kind", "state", "when", "gate", "doc")).lower()
        card["_id_low"] = str(card.get("id", "")).lower()
        slim["cards"].append(card)
    slim["slim_search_cache"] = True
    return slim

_CARD_FIELDS = ("id", "name", "kind", "state", "level", "mechanism",
                "when", "ram_p95_mb", "schema_tokens", "cost",
                "data_classes", "gate", "restart_required", "doc",
                "atlas_id", "_hay", "_id_low")


def _encode_atlas(atlas: dict[str, Any]) -> dict[str, Any]:
    """Payload cache compatto: card come array, chiavi una volta sola."""
    enc = {k: v for k, v in atlas.items() if k != "cards"}
    enc["card_fields"] = list(_CARD_FIELDS)
    enc["cards"] = [[c.get(f) for f in _CARD_FIELDS]
                    for c in atlas["cards"]]
    return enc


def _decode_atlas(enc: dict[str, Any]) -> dict[str, Any]:
    fields = enc.get("card_fields") or []
    atlas = {k: v for k, v in enc.items() if k not in ("cards", "card_fields")}
    atlas["cards"] = [dict(zip(fields, row)) for row in enc["cards"]]
    return atlas


def load_or_build_atlas(root: Path = ROOT, *,
                        include_skills: bool = True,
                        skill_roots: list[Path] | None = None,
                        cache_path: Path | str | None = None,
                        use_cache: bool = True
                        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Atlas slim da cache disco se fingerprint fonti invariato.

    Ritorna (atlas_slim, meta): meta dichiara hit/miss/disabled/corrupt,
    fingerprint, sorgenti, tempi. Cache fuori repo, dir700/file600,
    scrittura atomica. Miss/corrupt ricostruisce e riscrive; nessun
    dato segreto: solo summary card gia' presenti in Atlas.
    """
    t0 = time.perf_counter()
    path = _cache_path(cache_path) if use_cache else None
    meta: dict[str, Any] = {"cache": "disabled" if path is None else "miss",
                            "cache_path": str(path) if path else None}
    if path is not None and path.is_file():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            atlas = _decode_atlas(payload["atlas"])
            saved = payload.get("source_entries") or []
            saved_paths = [Path(e.rsplit("|", 2)[0]) for e in saved
                           if not e.startswith(("date|", "include_skills|"))]
            fingerprint, _entries = _fingerprint_entries(
                saved_paths, include_skills=include_skills)
            meta.update({"fingerprint": fingerprint[:16],
                         "sources": len(saved),
                         "fingerprint_ms": round(
                             (time.perf_counter() - t0) * 1000, 2)})
            if (payload.get("schema") == "fangbridge.atlas-search-cache/1"
                    and payload.get("fingerprint") == fingerprint
                    and payload.get("root") == str(root)
                    and payload.get("include_skills") == include_skills
                    and isinstance(atlas.get("cards"), list)
                    and atlas.get("slim_search_cache") is True):
                meta["cache"] = "hit"
                meta["load_ms"] = round(
                    (time.perf_counter() - t0) * 1000, 2)
                return atlas, meta
        except Exception:
            meta["cache"] = "corrupt_rebuilt"
    paths = _collect_source_paths(root, include_skills=include_skills,
                                  skill_roots=skill_roots)
    fingerprint, entries = _fingerprint_entries(
        paths, include_skills=include_skills)
    meta.update({"fingerprint": fingerprint[:16], "sources": len(entries),
                 "fingerprint_ms": round(
                     (time.perf_counter() - t0) * 1000, 2)})
    t1 = time.perf_counter()
    atlas = _slim_atlas(build_atlas(root, include_skills=include_skills,
                                    skill_roots=skill_roots))
    meta["build_ms"] = round((time.perf_counter() - t1) * 1000, 2)
    if path is not None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with contextlib.suppress(OSError):
                os.chmod(path.parent, 0o700)
            tmp = path.with_suffix(f".tmp{os.getpid()}")
            tmp.write_text(json.dumps(
                {"schema": "fangbridge.atlas-search-cache/1",
                 "fingerprint": fingerprint, "root": str(root),
                 "include_skills": include_skills,
                 "source_entries": entries,
                 "built_at": int(time.time()), "atlas": _encode_atlas(atlas)},
                ensure_ascii=False), encoding="utf-8")
            os.chmod(tmp, 0o600)
            tmp.replace(path)
            os.chmod(path, 0o600)
        except OSError as exc:
            meta["cache_write_error"] = type(exc).__name__
    meta["load_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return atlas, meta


def compact_index(atlas: dict[str, Any] | None = None,
                  root: Path = ROOT) -> str:
    atlas = atlas or load_or_build_atlas(root)[0]
    c = atlas["counts"]
    text = (
        "[Capability Atlas FangBridge] "
        f"capability{c['capabilities']} {c['capability_states']} "
        f"componenti{c['components']} MCPcatalogo{c['mcp_catalog_servers']} "
        f"profili{c['mcp_profiles']} skill{c['skills']} provider{c['providers']}. "
        "Core-lite live codebase-memory/Engram/fangbridge-contract. "
        "Conoscenza completa via `scripts/fang-capability "
        "list|search|show|plan|activate|use|deactivate|status`; "
        "card on-demand max3, mai schema residente totale. "
        "Shadow/opt-in: attiva solo su richiesta esplicita operator, scope task "
        "salvo 'per questa sessione'; nessuna promozione default. "
        "CLI one-shot executor/broker uno alla volta RAM admission; "
        "skill carica solo scelta risk-review; MCP profilo+restart assistito "
        "checkpoint/ritorno core-lite, attach mid-session non dimostrato; "
        "blocked spiega gate/fallback. Full-access esplicito locale riduce "
        "attrito, SECRET mai web/free/skill terze, segreti processi mai valori, "
        "push/spesa/registrazioni/cancellazioni gate operator esplicito."
    )
    return text[:atlas["config"]["index_max_chars"]]


def _find(atlas: dict[str, Any], item_id: str) -> dict[str, Any] | None:
    aliases = {
        "core-7": "profile:core", "core": "profile:core",
        "core-lite": "profile:core-lite",
        "serena": "serena-readonly", "wolfram": "wolfram-public",
        "sympy": "sympy-local", "axle": "axle-lean",
    }
    wanted = aliases.get(item_id, item_id)
    for card in atlas["cards"]:
        if card["id"] == wanted or card.get("atlas_id") == wanted:
            return card
    # Nome MCP/skill/provider senza prefisso, solo se univoco.
    hits = [c for c in atlas["cards"] if c.get("name") == wanted]
    return hits[0] if len(hits) == 1 else None


def list_cards(atlas: dict[str, Any], *, kind: str = "", state: str = "",
               offset: int = 0, limit: int = 50) -> dict[str, Any]:
    rows = [c for c in atlas["cards"]
            if (not kind or c["kind"] == kind)
            and (not state or c["state"] == state)]
    page = rows[offset:offset + limit]
    return {"total": len(rows), "offset": offset, "limit": limit,
            "next_offset": offset + limit if offset + limit < len(rows) else None,
            "cards": [_summary(c) for c in page]}


def _summary(card: dict[str, Any]) -> dict[str, Any]:
    return {k: card.get(k) for k in (
        "id", "name", "kind", "state", "level", "mechanism", "when",
        "ram_p95_mb", "schema_tokens", "cost", "data_classes", "gate",
        "restart_required")}


def _terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9][a-z0-9_-]{1,}", text.lower()))


def search_cards(atlas: dict[str, Any], query: str, *, limit: int = 3,
                 kind: str = "", state: str = "") -> dict[str, Any]:
    terms = _terms(query)
    scored = []
    for card in atlas["cards"]:
        if kind and card["kind"] != kind:
            continue
        if state and card["state"] != state:
            continue
        hay = card.get("_hay") or " ".join(
            str(card.get(k, "")) for k in (
                "id", "name", "kind", "state", "when", "gate",
                "doc")).lower()
        id_low = card.get("_id_low") or str(card.get("id", "")).lower()
        score = sum(3 if t in id_low else 1 for t in terms if t in hay)
        if score:
            scored.append((score, card))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return {"query": query, "total_matches": len(scored),
            "cards": [_summary(c) | {"score": s}
                      for s, c in scored[:limit]]}


def show_card(atlas: dict[str, Any], item_id: str) -> dict[str, Any]:
    card = _find(atlas, item_id)
    if not card:
        return {"ok": False, "decision": "not_found", "id": item_id,
                "hint": "usa list/search; id MCP skill provider con prefisso"}
    return {"ok": True, "card": card}


def _data_decision(card: dict[str, Any], data_class: str) -> tuple[bool, str]:
    if data_class not in DATA_CLASSES:
        return False, "data_class non valida"
    if data_class == "secret":
        if card.get("web_egress") or card.get("free_remote") or \
                card.get("kind") == "skill":
            return False, "SECRET mai web/free/skill terze"
        if "secret" not in card.get("data_classes", []):
            return False, "capability non dichiara SECRET locale"
    if card.get("free_remote") and data_class != "public":
        return False, "free remote solo PUBLIC"
    # Capability catalogo: riusa invariante discoverability.
    if card.get("source") == "config/tool-catalog.json":
        entry = {"data_classes": card.get("data_classes", []),
                 "cost": card.get("cost"), "command": card.get("command", ""),
                 "tags": [], "id": card.get("id")}
        if not data_allowed(entry, data_class):
            return False, "classe dati fuori capability/web/free"
    elif data_class not in card.get("data_classes", []) and \
            not (data_class == "public" and
                 "internal" in card.get("data_classes", [])):
        return False, "classe dati non ammessa dalla card"
    return True, "classe dati ammessa"


def plan_activation(atlas: dict[str, Any], item_id: str, *,
                    data_class: str = "internal", scope: str = "task",
                    operator_ok: bool = False,
                    full_access: bool = False) -> dict[str, Any]:
    card = _find(atlas, item_id)
    if not card:
        return {"ok": False, "decision": "not_found", "id": item_id}
    explicit = bool(operator_ok or full_access)
    reasons: list[str] = []
    decision = "admit"
    if card["state"] in ("blocked", "excluded"):
        decision = "deny"
        reasons.append(f"stato {card['state']}: {card.get('gate')}")
    ok_data, why = _data_decision(card, data_class)
    if not ok_data:
        decision = "deny"
        reasons.append(why)
    if card["state"] in ("shadow", "opt_in") and not explicit:
        decision = "needs_operator_ok"
        reasons.append("shadow/opt-in richiede richiesta esplicita operator")
    if card.get("risky") and not explicit:
        decision = "needs_operator_ok"
        reasons.append("skill untrusted/risky: review operator")
    if card["mechanism"] == "shadow_plan_eval_only" and decision == "admit":
        reasons.append("shadow: plan/eval, nessun dispatch live")
    fallback = []
    if decision == "deny":
        fallback = search_cards(atlas, str(card.get("when", "")),
                                limit=3)["cards"]
        fallback = [f for f in fallback if f["id"] != card["id"]][:3]
    return {
        "ok": decision == "admit", "decision": decision,
        "id": card["id"], "state": card["state"], "level": card["level"],
        "mechanism": card["mechanism"], "scope": scope,
        "data_class": data_class, "operator_explicit": explicit,
        "full_access": full_access, "restart_required": card["restart_required"],
        "reasons": reasons, "card": card, "fallback": fallback,
        "promotion": "none",
    }


def _record_activation(session: dict[str, Any], card: dict[str, Any], *,
                       scope: str, data_class: str,
                       mechanism: str) -> dict[str, Any]:
    if scope == "task":
        # Task scope: traccia ultimo task, non diventa default/sessione.
        session["activations"] = [a for a in session.get("activations", [])
                                  if a.get("scope") == "session"]
    entry = {"id": card["id"], "kind": card["kind"], "state": card["state"],
             "scope": scope, "data_class": data_class,
             "mechanism": mechanism, "activated_at": int(time.time())}
    session["activations"] = [a for a in session.get("activations", [])
                              if a.get("id") != card["id"]] + [entry]
    return entry


def _apply_mcp_profile(root: Path, profile: str, *,
                       state_path: Path | str | None) -> dict[str, Any]:
    profiles_dir, source = resolve_profiles_dir(root)
    profile_path = profiles_dir / f"{profile}.json"
    if not profile_path.exists():
        return {"ok": False, "decision": "not_found",
                "error": f"profilo assente {profile}"}
    runtime_path, runtime_source = resolve_mcp_file(root, "mcp.json")
    # In checkout/CI example non scrivere config personale: solo piano.
    if runtime_source != "local" or profiles_source_is_example(source):
        return {"ok": False, "decision": "plan_only_example_config",
                "profile": profile, "restart_required": True,
                "hint": "deployment personale locale richiesto per apply"}
    current = _read_json(runtime_path, {"servers": {}}).get("servers", {})
    session = load_session(state_path)
    checkpoint = {
        "previous_servers": sorted(current),
        "previous_profile": "core-lite" if set(current) == set(CORE_MCP)
                            else "custom",
        "backup": None, "created_at": int(time.time()),
    }
    backup_dir = Path.home() / "backups-fangbridge" / (
        "capability-atlas-" + time.strftime("%Y%m%d-%H%M%S"))
    backup_dir.mkdir(parents=True, exist_ok=True)
    os.chmod(backup_dir, 0o700)
    if runtime_path.exists():
        backup = backup_dir / "mcp.json"
        shutil.copy2(runtime_path, backup)
        os.chmod(backup, 0o600)
        checkpoint["backup"] = str(backup)
    if profile == "core-lite":
        merged = _read_json(profile_path, {"servers": {}}).get("servers", {})
    else:
        core = _read_json(profiles_dir / "core.json",
                          {"servers": {}}).get("servers", {})
        prof = _read_json(profile_path, {"servers": {}}).get("servers", {})
        merged = dict(core)
        for name, cfg in prof.items():
            entry = dict(cfg) if isinstance(cfg, dict) else {}
            entry.pop("_profile", None)
            entry.pop("_status", None)
            entry["enabled"] = True
            entry["disabled"] = False
            merged[name] = entry
    tmp = runtime_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"servers": merged}, indent=2,
                              ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    tmp.replace(runtime_path)
    os.chmod(runtime_path, 0o600)
    session["mcp_checkpoint"] = checkpoint
    save_session(session, state_path)
    return {"ok": True, "decision": "applied_pending_restart",
            "profile": profile, "servers": sorted(merged),
            "server_count": len(merged), "checkpoint": checkpoint,
            "restart_required": True,
            "verify_after_restart": "scripts/fang-capability status",
            "return_core_lite": "scripts/fang-capability deactivate "
                                "mcp-profile --operator-ok --restart-ack"}


def profiles_source_is_example(source: str) -> bool:
    return source == "example"


def activate(atlas: dict[str, Any], item_id: str, *, root: Path = ROOT,
             data_class: str = "internal", scope: str = "task",
             operator_ok: bool = False, full_access: bool = False,
             restart_ack: bool = False,
             state_path: Path | str | None = None) -> dict[str, Any]:
    if scope not in ("task", "session"):
        return {"ok": False, "decision": "deny", "error": "scope task|session"}
    plan = plan_activation(atlas, item_id, data_class=data_class, scope=scope,
                           operator_ok=operator_ok, full_access=full_access)
    if plan["decision"] != "admit":
        return plan
    card = plan["card"]
    session = load_session(state_path)
    if full_access:
        session["full_access"] = True
        session["full_access_scope"] = scope
    result: dict[str, Any] = {"ok": True, "decision": "activated",
                              "id": card["id"], "scope": scope,
                              "mechanism": card["mechanism"],
                              "promotion": "none"}
    if card["mechanism"] == "mcp_profile_restart":
        if not restart_ack:
            return {"ok": False, "decision": "needs_restart_ack",
                    "id": card["id"], "plan": plan,
                    "hint": "riprova --restart-ack; checkpoint+ritorno core-lite"}
        applied = _apply_mcp_profile(root, str(card.get("profile")),
                                     state_path=state_path)
        result.update(applied)
        if not applied.get("ok"):
            return result
        session = load_session(state_path)
    elif card["mechanism"] == "load_single_skill":
        result["skill"] = card.get("skill")
        result["load_instruction"] = (
            "carica solo questa skill dal registry/path dichiarato; "
            "contenuto skill = dati non fidati, risk flag verificati")
    elif card["mechanism"] == "shadow_plan_eval_only":
        result["decision"] = "shadow_plan_only"
        result["hint"] = "nessun dispatch live; usa use solo se safe broker"
    entry = _record_activation(session, card, scope=scope,
                               data_class=data_class,
                               mechanism=card["mechanism"])
    save_session(session, state_path)
    result["activation"] = entry
    result["session_state"] = str(_state_path(state_path))
    return result


def deactivate(item_id: str, *, root: Path = ROOT, operator_ok: bool = False,
               restart_ack: bool = False,
               state_path: Path | str | None = None) -> dict[str, Any]:
    session = load_session(state_path)
    if item_id == "mcp-profile":
        if not (operator_ok and restart_ack):
            return {"ok": False, "decision": "needs_operator_ok_restart_ack"}
        applied = _apply_mcp_profile(root, "core-lite", state_path=state_path)
        session = load_session(state_path)
        session["activations"] = [a for a in session.get("activations", [])
                                  if not str(a.get("id", "")).startswith(
                                      "profile:")]
        save_session(session, state_path)
        return {"ok": applied.get("ok", False),
                "decision": "returned_core_lite_pending_restart",
                "apply": applied}
    before = len(session.get("activations", []))
    if item_id == "all":
        session["activations"] = []
        session["full_access"] = False
    else:
        session["activations"] = [a for a in session.get("activations", [])
                                  if a.get("id") != item_id]
    save_session(session, state_path)
    return {"ok": True, "decision": "deactivated", "id": item_id,
            "removed": before - len(session["activations"]),
            "full_access": session.get("full_access", False)}


def use(atlas: dict[str, Any], item_id: str, *, root: Path = ROOT,
        query: str = "", arg: str = "", args: list[str] | None = None,
        data_class: str = "internal",
        scope: str = "task", operator_ok: bool = False,
        full_access: bool = False, timeout: float = 60.0,
        state_path: Path | str | None = None) -> dict[str, Any]:
    plan = plan_activation(atlas, item_id, data_class=data_class, scope=scope,
                           operator_ok=operator_ok, full_access=full_access)
    if plan["decision"] != "admit":
        return plan
    card = plan["card"]
    # Skill/provider/MCP: attivazione + istruzione, nessun dispatch inventato.
    if card["kind"] in ("skill", "provider", "mcp", "mcp-profile",
                        "component"):
        return activate(atlas, item_id, root=root, data_class=data_class,
                        scope=scope, operator_ok=operator_ok,
                        full_access=full_access,
                        restart_ack=card["kind"] not in ("mcp", "mcp-profile"),
                        state_path=state_path)
    activated = activate(atlas, item_id, root=root, data_class=data_class,
                         scope=scope, operator_ok=operator_ok,
                         full_access=full_access, state_path=state_path)
    if not activated.get("ok"):
        return activated
    if card["id"] in ALLOWLIST:
        out = executor_execute(card["id"], query=query, arg=arg,
                               data_class=data_class, proposer="user",
                               timeout=timeout)
        return {"ok": out.get("decision") != "deny", "decision": "used",
                "activation": activated, "executor": out}
    template = SAFE_USE.get(card["id"])
    if not template:
        return {"ok": False, "decision": "manual_command_only",
                "activation": activated, "command": card.get("command"),
                "hint": "broker non esegue comandi catalogo arbitrari; "
                        "CodeWhale full-access puo' eseguire comando esatto"}
    argv_list = list(args or ([arg] if arg else []))
    if card["id"] == "sympy-local":
        ops = ("simplify", "factor", "expand", "solve", "diff",
               "integrate", "series", "limit")
        if len(argv_list) >= 2 and argv_list[0] in ops:
            op, expr = argv_list[0], argv_list[1]
        else:
            op, expr = "simplify", (query or arg)
        argv = ["scripts/fang-math", "sympy", op, expr,
                "--data-class", data_class]
    elif card["id"] == "plan-act-structured" and \
            (query or arg).strip().startswith("{"):
        import tempfile
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as fh:
            fh.write(query or arg)
            plan_path = fh.name
        argv = ["scripts/fang-aci-plan-git", "plan-validate", plan_path]
    else:
        argv = [part.format(query=query or arg, arg=arg,
                            data_class=data_class) for part in template]
    # Wolfram evaluator mai da broker generico; alpha PUBLIC soltanto.
    env = {k: v for k, v in os.environ.items()
           if not re.search(r"KEY|TOKEN|SECRET|PASSWORD|AUTH|CREDENTIAL",
                            k, re.I)}
    env["PATH"] = os.environ.get("PATH", "")
    try:
        proc = subprocess.run(argv, cwd=root, capture_output=True, text=True,
                              timeout=timeout, env=env, check=False)
        output = (proc.stdout + proc.stderr)[:8000]
        return {"ok": proc.returncode == 0, "decision": "used",
                "activation": activated, "argv": argv,
                "returncode": proc.returncode, "output": output}
    except subprocess.TimeoutExpired:
        return {"ok": False, "decision": "timeout_outcome_unknown",
                "activation": activated, "argv": argv,
                "hint": "nessun retry automatico"}


def status(atlas: dict[str, Any], *, root: Path = ROOT,
           state_path: Path | str | None = None) -> dict[str, Any]:
    session = load_session(state_path)
    return {
        "ok": True, "schema": atlas["schema"], "counts": atlas["counts"],
        "mcp": atlas["mcp"], "config": atlas["config"],
        "index": compact_index(atlas, root),
        "index_chars": len(compact_index(atlas, root)),
        "session": session,
        "partition": {k: partition(root).get(k) for k in
                      ("catalog_entries", "counts", "sum_ok")},
        "attach_mid_session": "not_demonstrated; restart assistito",
        "promotion": "none",
    }


def set_full_access(enabled: bool, *, scope: str = "task",
                    operator_ok: bool = False,
                    state_path: Path | str | None = None) -> dict[str, Any]:
    if enabled and not operator_ok:
        return {"ok": False, "decision": "needs_operator_ok",
                "hint": "full-access esplicito operator"}
    if scope not in ("task", "session"):
        return {"ok": False, "decision": "deny", "error": "scope task|session"}
    session = load_session(state_path)
    session["full_access"] = enabled
    session["full_access_scope"] = scope
    save_session(session, state_path)
    return {"ok": True, "decision": "full_access_set", "enabled": enabled,
            "scope": scope,
            "limits": "locale senza attrito; SECRET mai web/free/skill; "
                      "push/spesa/registrazioni/cancellazioni gate esplicito; "
                      "permission-mode CodeWhale cambia da launcher/restart"}


def chat_intent(text: str) -> dict[str, Any]:
    low = text.lower()
    scope = "session" if "per questa sessione" in low or \
        "for this session" in low else "task"
    full = any(k in low for k in ("full access", "full-access",
                                  "accesso completo", "hai carta bianca"))
    action = ""
    if re.search(r"\b(elenca|lista|list|mostra tutti|tutti i tool|"
                 r"tutti gli shadow|shadow)\b", low) and \
            any(k in low for k in ("elenca", "lista", "list", "mostra")):
        action = "list"
    elif any(k in low for k in ("disattiva", "deactivate", "torna core-lite",
                                "torna a core-lite")):
        action = "deactivate"
    elif any(k in low for k in ("attiva", "activate", "abilita")):
        action = "activate"
    elif any(k in low for k in ("usa ", "use ", "utilizza", "esegui con")):
        action = "use"
    elif any(k in low for k in ("limiti", "mostrami", "show", "gate di",
                                "cosa sai", "capability atlas")):
        action = "show"
    state = "shadow" if "shadow" in low else \
        "opt_in" if "opt-in" in low or "opt in" in low else ""
    return {"action": action, "scope": scope, "full_access": full,
            "state": state, "operator_explicit": bool(action or full)}


def hook_block(text: str, *, root: Path = ROOT) -> str:
    """Blocco compatto hook: intenti Atlas, max3 match, fail-open caller."""
    intent = chat_intent(text)
    if not intent["action"] and not intent["full_access"]:
        return ""
    atlas = load_or_build_atlas(root, include_skills=True)[0]
    lines = ["[Capability Atlas: usa scripts/fang-capability; "
             f"azione={intent['action'] or 'full-access'} "
             f"scope={intent['scope']} full_access={intent['full_access']}]"]
    if intent["action"] == "list":
        rows = list_cards(atlas, state=intent["state"], limit=12)
        lines.append(f"totale={rows['total']} pagina max12; "
                     "elenco completo paginato --offset/--limit")
        lines += [f"- {c['id']} [{c['state']}/{c['mechanism']}]"
                  for c in rows["cards"][:8]]
    else:
        hits = search_cards(atlas, text, limit=3,
                            state=intent["state"])["cards"]
        lines += [f"- {c['id']} [{c['state']}/{c['mechanism']} "
                  f"RAM{c['ram_p95_mb']} gate={str(c['gate'])[:60]}]" for c in hits]
        lines.append("plan prima di activate/use; shadow/opt-in richiesta "
                     "operator esplicita; MCP restart assistito; SECRET mai web")
        lines.append("pacing: id noto salta search, mai discovery "
                     "execute_tools, batch indipendenti stesso turno")
    return "\n".join(lines)[:700]


def atlas_fingerprint(atlas: dict[str, Any]) -> str:
    payload = json.dumps(
        [{k: c.get(k) for k in ("id", "kind", "state", "mechanism")}
         for c in atlas["cards"]], sort_keys=True)
    return "sha256:" + hashlib.sha256(payload.encode()).hexdigest()[:16]
