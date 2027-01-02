"""Fase262: registro matrix API/provider/GPU/tool/MCP.

Inventario deterministico e offline. Nessun valore segreto: solo nomi env e
presenza/assenza. Le API pubbliche in quarantena sono incluse una per una nel
JSON; il Markdown ne mostra viste gerarchiche aggregate.
"""
from __future__ import annotations

import collections
import json
import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fangbridge.paths import fangbridge_root
from fangbridge.public_api_catalog import parse_readme

SCHEMA = "fangbridge.api-matrix/1"
DATE = "2026-12-29"
STATES = {"live", "shadow", "opt_in", "blocked", "excluded", "discarded",
          "observe", "inventory", "quarantine", "key_missing"}
KINDS = {"provider", "gpu", "api", "tool", "mcp", "component", "passport",
         "secret_name", "env_reference", "adapter", "public_api", "service"}
RISKS = {"low", "medium", "high", "critical"}
DATA_CLASSES = {"public", "public_publishable", "internal", "secret", "none"}
REQUIRED = ("id", "name", "kind", "state", "risk", "data_classes",
            "registration", "key", "quota", "models_tools", "cost",
            "privacy", "egress", "caps", "expiry", "gate", "rollback",
            "discard_reason", "outcome", "passport", "catalog_refs",
            "official_links", "verified_on", "verification_status",
            "owner", "next_action", "sources", "aliases")
RULES = [
    "Registrazioni/account/chiavi: solo operator; Muse prepara checklist ed eval.",
    "Free/trial: niente carta, eleggibilita EU/IT verificata su fonti ufficiali prima della chiave.",
    "Chiavi: solo nomi nel registro; valori in fonte segreti 600 fuori repo, iniezione processo, mai argv/log/chat/Git/contesto modello.",
    "Dati: free/trial/anonimi solo PUBLIC (pubblicabile dove indicato); INTERNAL locale/deterministico o pay operator; SECRET mai web/free/skill/modello.",
    "Shadow/opt-in/observe/quarantine non sono live: promozione per cella, outcome reali, beneficio >=10%, zero critici, gate operator.",
    "Write/delete/submit/upload/deploy/spesa: deny di default, gate operator per operazione.",
    "Quota/reset/scadenze UNKNOWN restano UNKNOWN: mai stimati; breaker/cap locali e ledger governano l'uso.",
    "Scarti registrati con motivo e condizione di riattivazione; alias dichiarati, nessun duplicato silenzioso.",
    "GPU remota: solo PUBLIC/sintetico, internet off di default, timeout+ledger quota, output untrusted.",
    "Rollback: disabilitare entry/alias, rimuovere chiave dalla fonte segreti se operator decide, tornare a locale/core-lite.",
]
ALIASES = {
    "cloudflare-api-token": "cloudflare",
    "cloudflare-api-key": "cloudflare",
    "zhipu-api-key": "zhipu-bigmodel",
    "zhipu-bigmodel-api-key": "zhipu-bigmodel",
    "ovh-anon": "ovh-ai-endpoints-anon",
    "ovh-anon-120b": "ovh-anon-120b",
    "openrouter-free": "openrouter-free",
    "nvidia-lightning": "nvidia-trial",
    "zai-flash": "z-ai-flash",
    "cohere-trial": "cohere-trial",
    "inferway-free": "inferway",
    "malibu-free": "malibu",
    "baseten-credits": "baseten",
    "munito-free": "munito-ai-fr-eu",
    "regolo-trial": "regolo-ai-italia-seeweb",
    "kilo-free-anon": "kilo-ai-gateway",
    "pollinations-night": "pollinations",
    "blockrun-free": "blockrun",
    "freeinference-free": "freeinference-harvard",
    "zhipu-bigmodel-free": "zhipu-bigmodel",
    "merkium-free": "merkium",
    "raon-free": "krafton-raon",
    "opentyphoon-free": "opentyphoon",
    "plugsky-free": "plugsky",
    "mixlayer-free": "mixlayer",
    "agnes-free": "agnes-ai",
    "novai-free": "novai",
}

PUBLIC_API_PATH_SCOPED_NAMES = {
    "answerline", "cloudmersive validate", "mapbox",
}
PUBLIC_API_ALIAS_OF = {
    "public-api-answerline-answerline-dev-docs":
        "public-api-answerline-answerline-dev",
}
PUBLIC_API_IDENTITY_NOTES = {
    "public-api-answerline-answerline-dev":
        "servizio AnswerLine; homepage del prodotto",
    "public-api-answerline-answerline-dev-docs":
        "documentazione API dello stesso servizio AnswerLine",
    "public-api-mapbox-docs-mapbox-com":
        "indice generale Mapbox: SDK, guide e riferimenti di più prodotti",
    "public-api-mapbox-docs-mapbox-com-api":
        "catalogo Web Services APIs: Maps, Navigation, Search e Accounts",
}


def slug(value: str) -> str:
    value = value.lower().replace("&", " and ")
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value or "unknown"


def _state(value: str) -> str:
    v = slug(value).replace("-", "_")
    if v in STATES:
        return v
    if any(x in v for x in ("scart", "discard", "excluded", "no_go")):
        return "discarded" if "scart" in v or "discard" in v else "excluded"
    if "observe" in v or "osserv" in v:
        return "observe"
    if "blocked" in v or "blocc" in v:
        return "blocked"
    if "opt" in v:
        return "opt_in"
    if "shadow" in v:
        return "shadow"
    if "live" in v or "active" in v or "attiv" in v:
        return "live"
    return "inventory"


def _risk(kind: str, state: str, text: str, data: list[str]) -> str:
    t = text.lower()
    if any(x in t for x in ("delete", "submit", "privilegiato", "wallet",
                            "private_key", "password", "secret", "sudo")):
        return "critical" if kind in {"secret_name", "mcp"} else "high"
    if kind in {"secret_name", "gpu"} or state in {"discarded", "excluded"}:
        return "high"
    if "internal" in data and kind in {"provider", "api", "gpu"}:
        return "high"
    if kind in {"provider", "api", "public_api"} or "public" in data:
        return "medium"
    return "low"


def _entry(eid: str, name: str, kind: str, state: str, source: str,
           detail: str = "", **kw: Any) -> dict[str, Any]:
    data = kw.pop("data_classes", ["public"] if kind in
                  {"provider", "api", "gpu", "public_api"} else ["internal"])
    text = f"{name} {detail} {kw}"
    return {
        "id": slug(eid), "name": name, "kind": kind, "state": _state(state),
        "risk": kw.pop("risk", _risk(kind, _state(state), text, data)),
        "data_classes": data,
        "registration": kw.pop("registration", {
            "required": "unknown", "owner": "operator", "card": "unknown",
            "eligibility": "unknown"}),
        "key": kw.pop("key", {"env_names": [], "presence": "unknown",
                              "storage": "secrets.env 600 fuori repo se presente"}),
        "quota": kw.pop("quota", {"limits": detail or "UNKNOWN",
                                  "reset": "UNKNOWN"}),
        "models_tools": kw.pop("models_tools", []),
        "cost": kw.pop("cost", "unknown"),
        "privacy": kw.pop("privacy", {"training": "unknown", "log": "unknown",
                                      "retention": "unknown"}),
        "egress": kw.pop("egress", []),
        "caps": kw.pop("caps", {}),
        "expiry": kw.pop("expiry", "UNKNOWN"),
        "gate": kw.pop("gate", "gate operator per attivazione/promozione"),
        "rollback": kw.pop("rollback",
                           "disabilita entry/alias; locale/core-lite"),
        "discard_reason": kw.pop("discard_reason", ""),
        "outcome": kw.pop("outcome", "UNKNOWN"),
        "passport": kw.pop("passport", ""),
        "catalog_refs": kw.pop("catalog_refs", [source]),
        "official_links": kw.pop("official_links", []),
        "verified_on": kw.pop("verified_on", DATE),
        "verification_status": kw.pop("verification_status",
                                      "inventario repo/docs; non live probe"),
        "owner": kw.pop("owner", "operator" if _state(state) in
                        {"blocked", "key_missing", "observe"} else "Muse"),
        "next_action": kw.pop("next_action", _next(_state(state))),
        "sources": kw.pop("sources", [source]),
        "aliases": kw.pop("aliases", []),
        "detail": detail,
    }


def _next(state: str) -> str:
    return {
        "live": "monitor quota/scadenze; nessuna promozione automatica",
        "shadow": "outcome reali appaiati; promozione solo gate operator",
        "opt_in": "attivazione per task con cap e data-class",
        "blocked": "decisione operator su gate/blocco dichiarato",
        "key_missing": "operator: registrazione no-carta + chiave via file",
        "observe": "rivalutare solo su bisogno nominato/evidenza nuova",
        "discarded": "nessuna; riattivazione solo condizione registrata",
        "excluded": "nessuna; non esporre a modello",
        "inventory": "classificare consumer/stato prima di wiring",
        "quarantine": "gate operator per-item prima di qualsiasi chiamata",
    }.get(state, "classificare")


def _merge(dst: dict[str, Any], src: dict[str, Any]) -> None:
    for key in ("catalog_refs", "sources", "aliases", "official_links",
                "models_tools", "egress"):
        for item in src.get(key, []):
            if item not in dst[key]:
                dst[key].append(item)
    for env in src.get("key", {}).get("env_names", []):
        if env not in dst["key"]["env_names"]:
            dst["key"]["env_names"].append(env)
    if src.get("passport") and not dst.get("passport"):
        dst["passport"] = src["passport"]
    if src.get("detail") and src["detail"] not in dst.get("detail", ""):
        dst["detail"] = (dst.get("detail", "") + " | " + src["detail"]).strip(" |")
    # Stato piu restrittivo vince, conflitto dichiarato nelle sources.
    rank = {"discarded": 9, "excluded": 8, "blocked": 7, "key_missing": 6,
            "quarantine": 5, "observe": 4, "shadow": 3, "opt_in": 2,
            "inventory": 1, "live": 0}
    if rank[src["state"]] > rank[dst["state"]]:
        dst["sources"].append(f"state-conflict:{dst['state']}->{src['state']}")
        dst["state"] = src["state"]
        dst["next_action"] = _next(src["state"])


def _add(entries: dict[str, dict[str, Any]], entry: dict[str, Any]) -> None:
    eid = ALIASES.get(entry["id"], entry["id"])
    entry["id"] = eid
    if eid in entries:
        _merge(entries[eid], entry)
    else:
        entries[eid] = entry


def _urls(text: str) -> list[str]:
    return sorted(set(re.findall(r"https://[^\s)\]|]+", text)))


def _public_api_id(item: Any) -> str:
    parts = urlparse(item.url)
    base = "public-api-" + slug(item.name + "-" + (parts.hostname or ""))
    path = parts.path.strip("/")
    if item.name.casefold() in PUBLIC_API_PATH_SCOPED_NAMES and path:
        return f"{base}-{slug(path)}"
    return base


def _privacy(text: str) -> dict[str, str]:
    t = text.lower()
    training = ("declared_no" if any(x in t for x in
                ("no-training", "no training", "zdr")) else
                "possible_or_declared" if "train" in t else "unknown")
    log = ("declared_no_store" if "no-store" in t else
           "possible" if any(x in t for x in ("log", "cache/community")) else
           "unknown")
    return {"training": training, "log": log, "retention": "unknown"}


def _registration(text: str, key_env: str = "") -> dict[str, str]:
    t = text.lower()
    return {
        "required": "yes" if key_env or "account" in t or "registr" in t else "unknown",
        "owner": "operator",
        "card": ("no" if any(x in t for x in ("no carta", "senza carta",
                                             "no-card")) else
                 "yes_blocker" if "carta" in t or "stripe" in t else "unknown"),
        "eligibility": ("EU/IT da verificare" if any(x in t for x in
                        ("eu", "italia", "eleggib")) else "unknown"),
    }


def _expiry(text: str) -> str:
    dates = re.findall(r"20\d\d-\d\d-\d\d", text)
    return "; ".join(sorted(set(dates))) if dates else "UNKNOWN"


def _reset(text: str) -> str:
    t = text.lower()
    if "00:00 utc" in t:
        return "00:00 UTC"
    if "reset utc" in t:
        return "UTC (ora non pubblicata)"
    if "/giorno" in t or "rpd" in t or "tpd" in t:
        return "giornaliero (ora UNKNOWN se non dichiarata)"
    if "/ora" in t or "rpm" in t:
        return "finestra minuto/ora"
    if "30 giorni" in t or "30g" in t:
        return "trial 30 giorni da attivazione operator"
    return "UNKNOWN"


def secret_names(root: Path) -> list[str]:
    candidates = [Path.home() / ".config/fangbridge/secrets.env"]
    names: list[str] = []
    for path in candidates:
        if not path.exists():
            continue
        for line in path.read_text(errors="ignore").splitlines():
            match = re.match(r"\s*(?:export\s+)?([A-Z][A-Z0-9_]{2,})\s*=", line)
            if match:
                names.append(match.group(1))
    return sorted(set(names))


def build(root: Path | None = None) -> dict[str, Any]:
    base = root or fangbridge_root()
    entries: dict[str, dict[str, Any]] = {}
    inventory: dict[str, Any] = {}

    # Provider config free-pool: fonte operativa quota/modello/chiave-nome.
    pool = tomllib.loads((base / "config/free-pool.toml").read_text())
    providers = pool.get("providers", {})
    inventory["free_pool_providers"] = len(providers)
    inventory["free_pool_aliases"] = {k: v.get("providers", [])
                                      for k, v in pool.get("aliases", {}).items()}
    for pid, cfg in providers.items():
        detail = json.dumps(cfg, ensure_ascii=False)
        env = cfg.get("api_key_env", "")
        state = "shadow" if any(x in pid for x in
                                ("free", "trial", "credits", "night", "anon")) \
            and pid not in {"ovh-anon", "ovh-anon-120b", "openrouter-free"} \
            else "live"
        if pid in {"inferway-free", "malibu-free", "baseten-credits",
                   "munito-free", "regolo-trial", "kilo-free-anon",
                   "pollinations-night", "blockrun-free"} or env and \
                pid.endswith("-free") and pid not in {"openrouter-free"}:
            state = "shadow"
        _add(entries, _entry(
            pid, pid, "provider", state, "config/free-pool.toml", detail,
            data_classes=["public_publishable"] if pid in
            {"kilo-free-anon", "pollinations-night"} else ["public"],
            registration=_registration(detail, env),
            key={"env_names": [env] if env else [],
                 "presence": "unknown",
                 "storage": "secrets.env 600 fuori repo" if env else "anonimo"},
            quota={"limits": json.dumps(cfg.get("quota", {})),
                   "reset": _reset(detail)},
            models_tools=[cfg.get("model", "UNKNOWN")],
            cost="free" if cfg.get("free") else "trial_or_pay",
            privacy=_privacy(detail),
            egress=[urlparse(cfg.get("base_url", "")).hostname or "UNKNOWN"],
            caps=cfg.get("quota", {}), expiry=_expiry(detail),
            official_links=[cfg["base_url"]] if cfg.get("base_url") else [],
            verified_on=str(cfg.get("quota", {}).get("verified_on", DATE)),
            verification_status="config repo; quota dichiarata",
            aliases=[pid]))

    # Docs234: tabelle provider/servizi/scartati.
    doc234 = (base / "docs/234-provider-free-token-tabella-completa.md").read_text()
    section = ""
    doc_rows = 0
    for line in doc234.splitlines():
        if line.startswith("## "):
            section = line[3:].strip()
        if not line.startswith("|") or "---" in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0] in {"Provider", "Servizio",
                                          "Provider/servizio", "Voce"}:
            continue
        if section.startswith("Stato manutenzione"):
            continue
        doc_rows += 1
        name = re.sub(r"\*\*", "", cells[0])
        detail = " | ".join(cells[1:])
        state = ("discarded" if section.startswith("6.") else
                 "key_missing" if section.startswith("4.") else
                 "shadow" if section.startswith(("2.", "3.")) else
                 "opt_in" if section.startswith("5.") else "live")
        if "opt-in" in detail:
            state = "opt_in"
        if "observe" in detail.lower() and state == "discarded":
            state = "observe"
        kind = "gpu" if "gpu" in name.lower() else "provider"
        _add(entries, _entry(
            slug(name), name, kind, state,
            "docs/234-provider-free-token-tabella-completa.md",
            f"{section}: {detail}",
            data_classes=["public_publishable"] if "pubblicabile" in detail
            else ["public"],
            registration=_registration(detail),
            quota={"limits": detail, "reset": _reset(detail)},
            models_tools=[cells[2]] if len(cells) > 2 else [],
            cost="free_or_trial" if state != "discarded" else "not_used",
            privacy=_privacy(detail), expiry=_expiry(detail),
            discard_reason=detail if state in {"discarded", "observe"} else "",
            outcome=detail, official_links=_urls(detail),
            verification_status="docs234 2026-12-28; non live probe"))
    inventory["docs234_rows"] = doc_rows

    # Registro scarti: righe tabella + sezioni provider recenti.
    scarti = (base / "docs/REGISTRO-SCARTI.md").read_text()
    scarti_rows = 0
    for line in scarti.splitlines():
        if not line.startswith("|") or "---" in line:
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2 or cells[0].lower() in {"nome", "provider",
                                                  "componente", "voce"}:
            continue
        scarti_rows += 1
        name = re.sub(r"[*`]", "", cells[0])[:120]
        detail = " | ".join(cells[1:])
        _add(entries, _entry(slug(name), name, "service", "discarded",
                             "docs/REGISTRO-SCARTI.md", detail,
                             discard_reason=detail,
                             verification_status="registro scarti repo"))
    inventory["registro_scarti_table_rows"] = scarti_rows
    inventory["registro_scarti_sections"] = len(re.findall(r"^## ", scarti, re.M))

    # Componenti, catalogo tool, MCP, passport.
    components = json.loads((base / "config/component-state.json").read_text())["components"]
    inventory["components"] = len(components)
    for comp in components:
        _add(entries, _entry(comp["id"], comp["id"], "component",
                             comp["state"], "config/component-state.json",
                             comp.get("detail", ""),
                             official_links=[comp["doc"]] if comp.get("doc") else [],
                             catalog_refs=["config/component-state.json",
                                           comp.get("doc", "")],
                             verification_status="component-state repo"))
    catalog = json.loads((base / "config/tool-catalog.json").read_text())["entries"]
    inventory["tool_catalog"] = len(catalog)
    for tool in catalog:
        _add(entries, _entry(
            tool["id"], tool.get("name", tool["id"]), "tool", tool["state"],
            "config/tool-catalog.json", tool.get("when", ""),
            data_classes=tool.get("data_classes", ["internal"]),
            models_tools=[tool.get("command", "")],
            cost=tool.get("cost", "unknown"),
            caps={"ram_mb": tool.get("ram_mb"),
                  "schema_tokens": tool.get("schema_tokens")},
            gate=tool.get("gate") or "gate operator per attivazione/promozione",
            official_links=[tool["doc"]] if tool.get("doc") else [],
            verification_status="tool-catalog repo"))
    mcp_path = base / "mcp-catalog.json"
    if not mcp_path.exists():
        mcp_path = base / "config/examples/mcp-catalog.json"
    mcp = json.loads(mcp_path.read_text())["servers"]
    core_lite_path = base / "config/examples/mcp-profiles/core-lite.json"
    core_lite_servers = set(json.loads(core_lite_path.read_text())["servers"])
    inventory["mcp_catalog_source"] = str(mcp_path.relative_to(base))
    inventory["mcp_servers"] = len(mcp)
    for mid, cfg in mcp.items():
        detail = " ".join(str(cfg.get(k, "")) for k in
                          ("_note", "_profile", "_status", "_exclude_reason"))
        state = ("excluded" if cfg.get("_status") == "excluded" or
                 cfg.get("_profile") == "escluso" else
                 "live" if cfg.get("enabled") and not cfg.get("disabled")
                 else "shadow")
        # The owner's Sprint 1 decision makes the public core-lite profile
        # canonical for fangbridge-contract's declared state. Keep the
        # catalog's enabled/disabled fields unchanged; they are activation
        # metadata and are not the status source for this profile entry.
        if mid == "fangbridge-contract" and mid in core_lite_servers:
            state = "live"
        _add(entries, _entry(mid, mid, "mcp", state, "mcp-catalog.json",
                             detail, models_tools=[str(cfg.get("command", ""))],
                             egress=[cfg["url"]] if cfg.get("url") else ["local stdio"],
                             discard_reason=str(cfg.get("_exclude_reason", "")),
                             verification_status="mcp-catalog repo; enabled flag"))
    passports = json.loads((base / "config/capability-passports.json").read_text())["passports"]
    inventory["passports"] = len(passports)
    for passport in passports:
        epi = passport.get("epistemic", {})
        _add(entries, _entry(
            passport["id"], passport["id"],
            "provider" if passport.get("kind") == "provider" else "passport",
            passport["state"], "config/capability-passports.json",
            json.dumps(passport, ensure_ascii=False),
            data_classes=passport.get("data_classes", ["public"]),
            cost=passport.get("cost", "unknown"),
            egress=[e.get("destination", "") for e in passport.get("egress", [])],
            caps=passport.get("envelope", {}),
            expiry=f"probe {epi.get('probe_date','UNKNOWN')} TTL {epi.get('ttl_days','UNKNOWN')}d",
            outcome=f"{epi.get('status','UNKNOWN')}: {epi.get('source','')}",
            passport=passport["id"],
            rollback=passport.get("rollback", ""),
            verified_on=str(epi.get("probe_date", DATE)),
            verification_status="capability passport repo"))

    # Kaggle/GPU e Freebuff: superfici separate, nessuna esclusa.
    kaggle = [
        ("kaggle", "Kaggle account/API", "gpu", "observe",
         "GPU T4 x2, 29GB RAM sessione, quota GPU settimanale ~30h, sessione max 12h; dataset/modelli/notebook"),
        ("kaggle-mcp-official", "Kaggle MCP ufficiale", "mcp", "observe",
         "https://www.kaggle.com/mcp OAuth/token; ~76 tool da riverificare; broker allowlist read-only max5-8"),
        ("kagglehub", "kagglehub", "api", "observe",
         "download/upload dataset/modelli/notebook; cache cap/retention; upload egress gate"),
        ("kaggle-cli-sdk", "Kaggle CLI/SDK", "api", "blocked",
         "competitions/datasets/kernels/models; delete/submit/push deny default gate per-operazione"),
        ("kaggle-mcp-server-thirdparty", "kaggle-mcp-server terzi", "mcp", "discarded",
         "conteggi incoerenti, token completo, write/submit/delete, duplica ufficiale"),
        ("timsch11-kaggle-mcp", "timsch11/kaggle-mcp", "mcp", "observe",
         "pattern sicurezza; maintainer singolo, write/run/submit, HTTP token-in-path off"),
        ("kaggle-gpu-kernel", "Kaggle GPU kernel", "gpu", "blocked",
         "kernel script PUBLIC, is_private, internet off, timeout+ledger, output untrusted"),
    ]
    for eid, name, kind, state, detail in kaggle:
        _add(entries, _entry(
            eid, name, kind, state, "docs/257-kaggle-freebuff-registro.md",
            detail, data_classes=["public"],
            registration={"required": "yes", "owner": "operator",
                          "card": "no_expected_verify",
                          "eligibility": "account operator; telefono GPU/internet da verificare"},
            key={"env_names": ["KAGGLE_API_TOKEN"], "presence": "missing",
                 "storage": "secrets.env 600 fuori repo; mai config/argv"},
            quota={"limits": detail, "reset": "settimanale GPU; API rate dinamico 429"},
            models_tools=["dataset", "models", "notebooks", "GPU T4x2"],
            cost="free_quota", privacy={"training": "unknown",
                                        "log": "cloud disclosure",
                                        "retention": "notebook/output versionati"},
            egress=["kaggle.com"], caps={"gpu_hours_week": 30,
                                         "session_hours": 12,
                                         "ram_gb": 29},
            gate="G0 operator account/token/caso nominato; write/submit/delete per-operazione",
            discard_reason=detail if state == "discarded" else "",
            official_links=["https://www.kaggle.com/docs/api",
                            "https://www.kaggle.com/docs/mcp",
                            "https://www.kaggle.com/docs/notebooks"],
            owner="operator", next_action="fase Key: account/token operator, poi shadow read-only PUBLIC"))
    _add(entries, _entry(
        "freebuff", "Freebuff", "provider", "discarded",
        "docs/257-kaggle-freebuff-registro.md",
        "ads/training/vendita dati, ToS vieta wrapper/headless/agenti autonomi",
        discard_reason="privacy/ToS incompatibili; riattivazione solo permesso scritto API + no-training/no-ads + gate operator",
        official_links=[], owner="operator",
        next_action="nessuna integrazione; uso manuale fuori FangBridge scelta operator"))

    # Adapter/moduli provider-gateway-MCP nel repo.
    adapter_files = []
    for path in sorted(base.rglob("*.py")):
        rel = str(path.relative_to(base))
        if any(part in rel for part in (".venv/", "build/", "mutants/",
                                        "__pycache__/", "tests/")):
            continue
        if re.search(r"(adapter|provider|gateway|mcp)", path.name):
            adapter_files.append(rel)
            _add(entries, _entry(slug(rel), rel, "adapter", "inventory",
                                 "repo adapter scan", rel,
                                 official_links=[rel],
                                 verification_status="file repo presente"))
    inventory["adapter_files"] = len(adapter_files)

    # Env names repo + secrets names: nessuna esclusa, valori mai letti.
    env_names: set[str] = set()
    hosts: collections.Counter[str] = collections.Counter()
    try:
        tracked = subprocess.run(
            ["git", "ls-files"], cwd=base, capture_output=True, text=True,
            timeout=20, check=True).stdout.splitlines()
        paths = [base / item for item in tracked]
        inventory["repo_inventory_basis"] = "git ls-files tracked + local mcp/secrets names"
    except Exception:
        paths = [path for path in base.rglob("*") if path.is_file() and not any(
            part in str(path) for part in (".venv/", "build/", "mutants/",
                                           "__pycache__/", ".git/"))]
        inventory["repo_inventory_basis"] = "filesystem walk fallback (no git)"
    tracked_like = 0
    for path in paths:
        if not path.is_file():
            continue
        tracked_like += 1
        if path.suffix not in {".py", ".toml", ".json", ".md", ".sh",
                               ".yaml", ".yml"}:
            continue
        text = path.read_text(errors="ignore")
        env_names.update(re.findall(
            r"\b([A-Z][A-Z0-9_]{2,}_(?:API_KEY|TOKEN|SECRET|KEY|PASSWORD))\b",
            text))
        for url in re.findall(r"https?://[^\s\"'\)\]]+", text):
            try:
                host = urlparse(url).hostname
            except ValueError:
                host = None
            if host:
                hosts[host] += 1
    secrets = secret_names(base)
    inventory.update({
        "repo_files_walked": tracked_like,
        "repo_env_names": len(env_names),
        "secret_env_names": len(secrets),
        "secret_env_names_list": secrets,
        "repo_hosts_unique": len(hosts),
        "repo_hosts_top": hosts.most_common(40),
    })
    env_owner: dict[str, str] = {}
    for entry in entries.values():
        for env in entry["key"]["env_names"]:
            env_owner[env] = entry["id"]
    for env in sorted(env_names | set(secrets)):
        presence = "present" if env in secrets else "missing_or_unknown"
        if env in env_owner:
            owner_entry = entries[env_owner[env]]
            owner_entry["key"]["presence"] = presence
            continue
        fixture = any(x in env for x in ("TEST", "FAKE", "EXAMPLE", "DUMMY"))
        _add(entries, _entry(
            slug(env), env, "secret_name" if env in secrets else "env_reference",
            "excluded" if fixture else "inventory",
            "secrets names/repo env scan",
            "nome env inventariato; valore mai letto/registrato",
            data_classes=["secret"],
            key={"env_names": [env], "presence": presence,
                 "storage": "secrets.env 600 fuori repo se presente"},
            gate="classificare consumer prima di wiring; mai valore nel modello",
            discard_reason="fixture/test" if fixture else "",
            verification_status="nome presente in repo/secrets; consumer da riconciliare"))

    # Public APIs quarantena: ogni voce inclusa nel JSON.
    manifest = json.loads((base / "config/public-apis-manifest.json").read_text())
    snapshot = (base / manifest["snapshot_path"]).read_text()
    public_entries, stats = parse_readme(snapshot)
    inventory["public_apis"] = stats
    inventory["public_apis_manifest"] = manifest["counts"]
    public_apis = []
    for item in public_entries:
        api_id = _public_api_id(item)
        public_api = {
            "id": api_id,
            "name": item.name, "kind": "public_api", "state": "quarantine",
            "risk": "high" if item.marketplace or item.auth not in {"No", ""}
            else "medium",
            "data_classes": ["public"],
            "registration": {"required": item.auth, "owner": "operator",
                             "card": "unknown", "eligibility": "unknown"},
            "key": {"env_names": [], "presence": "unknown",
                    "storage": "secrets.env 600 se operator registra"},
            "quota": {"limits": "UNKNOWN", "reset": "UNKNOWN"},
            "models_tools": item.categories, "cost": "unknown",
            "privacy": {"training": "unknown", "log": "unknown",
                        "retention": "unknown"},
            "egress": [urlparse(item.url).hostname or ""],
            "caps": {}, "expiry": "UNKNOWN",
            "gate": "gate operator per-item: docs ufficiali/carta/EU/rate/PUBLIC",
            "rollback": "non attivare; rimuovi allowlist/chiave",
            "discard_reason": "", "outcome": "UNKNOWN", "passport": "",
            "catalog_refs": ["config/public-apis-manifest.json"],
            "official_links": [item.url], "verified_on": manifest["fetched"],
            "verification_status": "snapshot quarantena; nessuna chiamata",
            "owner": "operator", "next_action": "gate per-item prima di uso",
            "sources": ["data/quarantine/public-apis/README.snapshot.md"],
            "aliases": [], "detail": item.description,
            "auth": item.auth, "https": item.https, "cors": item.cors,
            "marketplace": item.marketplace, "occurrences": item.occurrences,
        }
        if api_id in PUBLIC_API_ALIAS_OF:
            public_api["alias_of"] = PUBLIC_API_ALIAS_OF[api_id]
        if api_id in PUBLIC_API_IDENTITY_NOTES:
            public_api["identity_note"] = PUBLIC_API_IDENTITY_NOTES[api_id]
        public_apis.append(public_api)

    canonical = sorted(entries.values(), key=lambda e: (e["state"], e["kind"],
                                                        e["id"]))
    all_entries = canonical + public_apis
    inventory["canonical_entries"] = len(canonical)
    inventory["total_entries_including_public_apis"] = len(all_entries)
    inventory["accounted_excluded_sponsor_mcp_rows"] = \
        stats["rows_excluded_sponsor_mcp"]
    inventory["duplicates_merged_public_apis"] = stats["duplicates_merged"]
    inventory["alias_map"] = ALIASES
    inventory["free_pool_alias_targets_missing"] = sorted(
        {p for vals in inventory["free_pool_aliases"].values() for p in vals
         if ALIASES.get(p, p) not in entries})

    def view(key: str) -> dict[str, dict[str, Any]]:
        grouped: dict[str, list[str]] = collections.defaultdict(list)
        for entry in all_entries:
            values = entry[key] if isinstance(entry[key], list) else [entry[key]]
            for value in values:
                grouped[str(value)].append(entry["id"])
        return {k: {"count": len(v), "ids": sorted(v)}
                for k, v in sorted(grouped.items())}

    return {
        "schema": SCHEMA, "date": DATE,
        "note": "Registro matrix completo; solo nomi chiave, mai valori. "
                "UNKNOWN esplicito. Public APIs quarantena incluse una per una.",
        "rules": RULES,
        "schema_fields": list(REQUIRED),
        "inventory_reconciliation": inventory,
        "hierarchies": {
            "by_state": view("state"), "by_kind": view("kind"),
            "by_risk": view("risk"), "by_data_class": view("data_classes"),
            "by_owner": view("owner"),
        },
        "entries": canonical,
        "public_apis": public_apis,
    }


def validate(matrix: dict[str, Any]) -> list[str]:
    findings: list[str] = []
    if matrix.get("schema") != SCHEMA:
        findings.append("schema errato")
    entries = matrix.get("entries", []) + matrix.get("public_apis", [])
    canonical_ids = [e.get("id") for e in matrix.get("entries", [])]
    if len(canonical_ids) != len(set(canonical_ids)):
        findings.append("id canonici duplicati")
    public_apis = matrix.get("public_apis", [])
    public_api_ids = [entry.get("id") for entry in public_apis]
    if len(public_api_ids) != len(set(public_api_ids)):
        findings.append("ID public API duplicati")
    public_api_by_id = {entry.get("id"): entry for entry in public_apis}
    for entry in public_apis:
        alias_target = entry.get("alias_of")
        if alias_target is None:
            continue
        if not isinstance(alias_target, str) or not alias_target:
            findings.append(f"{entry.get('id')}: alias_of non valido")
        elif alias_target not in public_api_by_id:
            findings.append(f"{entry.get('id')}: alias_of target mancante")
        elif alias_target == entry.get("id"):
            findings.append(f"{entry.get('id')}: alias_of autoriferito")
        elif public_api_by_id[alias_target].get("alias_of"):
            findings.append(f"{entry.get('id')}: catena alias non supportata")
    for entry in entries:
        missing = [f for f in REQUIRED if f not in entry]
        if missing:
            findings.append(f"{entry.get('id')}: campi mancanti {missing}")
        if entry.get("state") not in STATES:
            findings.append(f"{entry.get('id')}: state {entry.get('state')}")
        if entry.get("kind") not in KINDS:
            findings.append(f"{entry.get('id')}: kind {entry.get('kind')}")
        if entry.get("risk") not in RISKS:
            findings.append(f"{entry.get('id')}: risk {entry.get('risk')}")
        if not set(entry.get("data_classes", [])) <= DATA_CLASSES:
            findings.append(f"{entry.get('id')}: data_classes")
        blob = json.dumps(entry, ensure_ascii=False)
        if re.search(r"(sk-[A-Za-z0-9]{20,}|KGAT_[A-Za-z0-9]+|"
                     r"ghp_[A-Za-z0-9]{20,})", blob):
            findings.append(f"{entry.get('id')}: possibile valore segreto")
    inv = matrix.get("inventory_reconciliation", {})
    if inv.get("total_entries_including_public_apis") != len(entries):
        findings.append("conteggio totale non riconciliato")
    if inv.get("public_apis", {}).get("entries_unique") != \
            len(matrix.get("public_apis", [])):
        findings.append("public APIs non riconciliate")
    for name, grouped in matrix.get("hierarchies", {}).items():
        if name == "by_data_class":
            continue
        if sum(v["count"] for v in grouped.values()) != len(entries):
            findings.append(f"gerarchia {name} non riconciliata")
    return findings


def _cell(value: Any, limit: int = 180) -> str:
    text = json.dumps(value, ensure_ascii=False, sort_keys=True) if isinstance(
        value, (dict, list)) else str(value)
    text = text.replace("|", "/").replace("\n", " ")
    return text[:limit] + ("…" if len(text) > limit else "")


def _duplicate_public_api_ids(
        rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    for row in rows:
        grouped[row["id"]].append(row)
    return {entry_id: items for entry_id, items in grouped.items()
            if len(items) > 1}


def render_md(matrix: dict[str, Any]) -> str:
    inv = matrix["inventory_reconciliation"]
    entries = matrix["entries"]
    lines = [
        "# Registro matrix API/provider/GPU/tool/MCP — Fase262",
        "",
        f"Data: {matrix['date']}. Generato da `scripts/fang-api-matrix generate`. "
        "Fonte machine-readable: `config/api-matrix.json`. Solo nomi chiave, "
        "mai valori. UNKNOWN esplicito, nessuna registrazione/chiamata.",
        "",
        "## Regole",
        *[f"- {rule}" for rule in matrix["rules"]],
        "",
        "## Schema validato",
        "",
        "`" + "`, `".join(matrix["schema_fields"]) + "`",
        "",
        "## Riconciliazione inventario",
        "",
        "| Fonte | Conteggio |",
        "|---|---:|",
    ]
    for key in ("repo_files_walked", "free_pool_providers", "docs234_rows",
                "registro_scarti_table_rows", "registro_scarti_sections",
                "components", "tool_catalog", "mcp_servers", "passports",
                "adapter_files", "repo_env_names", "secret_env_names",
                "repo_hosts_unique", "canonical_entries"):
        lines.append(f"| {key} | {inv.get(key)} |")
    lines += [
        f"| public_apis_unique | {inv['public_apis']['entries_unique']} |",
        f"| public_apis_excluded_sponsor_mcp_rows | "
        f"{inv['accounted_excluded_sponsor_mcp_rows']} |",
        f"| public_apis_duplicates_merged | "
        f"{inv['duplicates_merged_public_apis']} |",
        f"| totale entry incluse public APIs | "
        f"{inv['total_entries_including_public_apis']} |",
        "",
        "Alias dichiarati: `" + json.dumps(inv["alias_map"], sort_keys=True) + "`",
        "",
        f"Target alias free-pool mancanti: "
        f"{inv['free_pool_alias_targets_missing'] or 'nessuno'}",
        "",
    ]
    api_id_collisions = _duplicate_public_api_ids(matrix["public_apis"])
    api_identity_rows = sorted(
        (entry for entry in matrix["public_apis"]
         if entry.get("alias_of") or entry.get("identity_note")),
        key=lambda entry: entry["id"])
    lines += [
        "## Identità public API", "",
        "Record e URL di origine restano preservati. Gli alias mantengono un "
        "ID proprio e puntano all'ID canonico; gli ambiti distinti restano "
        "separati.", "",
        "| ID | URL ufficiali | Relazione/perimetro |",
        "|---|---|---|",
    ]
    if api_identity_rows:
        for entry in api_identity_rows:
            relation = entry.get("identity_note", "")
            if entry.get("alias_of"):
                relation = f"alias di `{entry['alias_of']}`; {relation}"
            lines.append(
                f"| `{entry['id']}` | "
                f"{_cell(entry.get('official_links', []), 700)} | "
                f"{_cell(relation, 700)} |")
    else:
        lines.append("| Nessuna relazione esplicita | — | — |")
    lines += ["", "### Collisioni ID public API non risolte", ""]
    if api_id_collisions:
        lines += ["| ID | URL ufficiali |", "|---|---|"]
        for entry_id, rows in sorted(api_id_collisions.items()):
            urls = sorted({url for row in rows
                           for url in row.get("official_links", [])})
            lines.append(f"| `{entry_id}` | {_cell(urls, 700)} |")
    else:
        lines.append("Nessuna.")
    lines.append("")
    for title, key in (("Stato", "by_state"), ("Tipo", "by_kind"),
                       ("Rischio", "by_risk"), ("Classe dati", "by_data_class"),
                       ("Owner", "by_owner")):
        lines += [f"## Vista gerarchica per {title.lower()}", "",
                  "| Gruppo | Conteggio | ID |", "|---|---:|---|"]
        for group, data in matrix["hierarchies"][key].items():
            ids = ", ".join(data["ids"][:40])
            if data["count"] > 40:
                ids += f", … (+{data['count']-40} nel JSON)"
            lines.append(f"| {group} | {data['count']} | {_cell(ids, 500)} |")
        lines.append("")
    lines += ["## Entry canoniche", "",
              "| ID | Tipo | Stato | Rischio | Dati | Chiave nome/presenza | "
              "Quota/reset | Modelli/tool | Costo | Privacy | Egress | Scadenza | "
              "Gate | Owner/prossima azione | Link/doc |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for e in entries:
        lines.append("| " + " | ".join(_cell(x) for x in (
            e["id"], e["kind"], e["state"], e["risk"],
            ",".join(e["data_classes"]),
            f"{','.join(e['key']['env_names']) or '-'} / {e['key']['presence']}",
            f"{e['quota']['limits']} / {e['quota']['reset']}",
            e["models_tools"], e["cost"], e["privacy"], e["egress"],
            e["expiry"], e["gate"], f"{e['owner']}: {e['next_action']}",
            e["official_links"] or e["sources"])) + " |")
    lines += ["", "## Dettaglio registrazione/cap/outcome/rollback/scarti", "",
              "| ID | Registrazione carta/eleggibilita | Cap | Outcome/passport | "
              "Rollback | Scarto | Verifica |",
              "|---|---|---|---|---|---|---|"]
    for e in entries:
        lines.append("| " + " | ".join(_cell(x) for x in (
            e["id"], e["registration"], e["caps"],
            f"{e['outcome']} / {e['passport']}", e["rollback"],
            e["discard_reason"],
            f"{e['verified_on']} {e['verification_status']}")) + " |")
    categories: collections.Counter[str] = collections.Counter()
    auth: collections.Counter[str] = collections.Counter()
    for item in matrix["public_apis"]:
        categories.update(item["models_tools"])
        auth[item["auth"]] += 1
    lines += ["", "## Public APIs quarantena — viste", "",
              "Ogni voce e inclusa una per una in `config/api-matrix.json` "
              "(`public_apis`), stato quarantine, gate operator per-item. "
              "Qui viste aggregate per non duplicare 2.844 righe nel Markdown.",
              "", "| Categoria | Conteggio |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(categories.items())]
    lines += ["", "| Auth | Conteggio |", "|---|---:|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(auth.items())]
    lines.append("")
    return "\n".join(lines)
