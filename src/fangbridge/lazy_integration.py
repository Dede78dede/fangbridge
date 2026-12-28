"""Fase136/139/142 — self-model, selector lazy, report skeleton.

Principio: utente/LLM propongono bisogno o id catalogo; admission
deterministica FangBridge decide. Nessuno spawn, nessuna promozione live,
nessuna modifica config MCP: il piano dice cosa caricare uno alla volta,
con quale meccanismo reale (gia' live, CLI one-shot, shadow eval, oppure
profilo MCP con restart) e perche' un componente e' negato.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from fangbridge.discoverability import (component_states, data_allowed,
                                        intent_route, load_catalog, search,
                                        web_egress)
from fangbridge.ram_manager import admit_ram, dynamic_budget

ROOT = Path(__file__).resolve().parents[2]
CORE_IDS = ("codebase-memory", "engram-core", "fangbridge-contract")
CORE_MCP = ("codebase-memory", "Engram", "fangbridge-contract")
LEVELS = {
    "L0": "identity+core-lite sempre in sessione",
    "L1": "live non-core: CLI/libreria on-demand, non schema residente",
    "L2": "shadow: solo eval/plan, mai dispatch live",
    "L3": "opt_in: one-shot CLI o profilo MCP con restart esplicito",
    "L4": "blocked/excluded: gate prima, mai selezione automatica",
}
PRIVILEGED = {"profile-privilegiato", "core-7"}
# Misure PSS/RSS note da fasi precedenti; ram_mb catalogo resta stima
# dichiarata. ram_p95 e' prudenziale: max(dichiarata, misura nota).
MEASURED_RAM_MB = {
    "playwright-public": 419, "serena-readonly": 278,
    "mcpproxy-go": 156, "jscpd-clones": 49,
    "markitdown-local": 106, "semgrep-local": 140,
    "dbhub-snapshot": 140, "dsh-launcher-headless": 239,
    "dsh-agent-acp": 257,
}
# Catalogo = capability selezionabili; component-state = sottosistemi
# owner. Le voci catalogo senza componente omonimo non sono drift:
# sono capability di dettaglio con owner aggregato dichiarato qui.
CATALOG_OWNER = {
    "codebase-memory": "core-lite", "fangbridge-contract": "core-lite",
    "codewhale-web": "launcher-dashboard",
    "native-web-search": "sandbox-quota",
    "ollama-local": "openfang",
    "quality-security-backup": "quality-baseline",
    "tui-budget-hook": "budget-policy",
    "memory-merge-copy": "vnext-r4-memory-storage",
    "jscpd-clones": "p1-candidates", "markitdown-local": "p1-candidates",
    "dsh-launcher-headless": "dsh-harness", "dsh-agent-acp": "dsh-harness",
    "aci-feedback": "aci-plan-git", "plan-act-structured": "aci-plan-git",
    "git-proposal": "aci-plan-git",
    "wolfram-public": "math-formal", "axle-lean": "math-formal",
    "sympy-local": "math-formal", "capability-atlas": "capability-atlas",
}
for _profile in ("coding", "matematica", "memoria", "nicchia",
                 "privilegiato", "proattivo", "telefono", "web"):
    CATALOG_OWNER[f"profile-{_profile}"] = "core-lite"
COMPONENT_AGGREGATES = {"core-lite", "openfang", "p1-candidates", "webui"}


def _hash_files(root: Path, rels: list[str]) -> str:
    h = hashlib.sha256()
    for rel in rels:
        p = root / rel
        h.update(rel.encode())
        h.update(p.read_bytes() if p.exists() else b"<missing>")
    return "sha256:" + h.hexdigest()[:16]


def _git_head(root: Path) -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=root,
            capture_output=True, text=True, timeout=3, check=False)
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _level(entry: dict[str, Any]) -> str:
    if entry.get("id") in CORE_IDS:
        return "L0"
    return {"live": "L1", "shadow": "L2", "opt_in": "L3"}.get(
        str(entry.get("state")), "L4")


def _trust(entry: dict[str, Any]) -> str:
    """Trust deterministica da provenienza/stato, mai description libera."""
    if entry.get("id") in CORE_IDS:
        return "core_curated_local"
    if entry.get("state") in ("blocked", "excluded"):
        return "not_trusted_for_auto_load"
    if entry.get("state") == "shadow":
        return "curated_shadow_eval_only"
    if web_egress(entry):
        return "curated_public_web_untrusted_content"
    return "curated_local_opt_in" if entry.get("state") == "opt_in" \
        else "curated_local_live"


def _privileges(entry: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if entry.get("id") in PRIVILEGED:
        out.append("privileged_profile_operator_gate")
    if entry.get("kind") in ("mcp", "mcp-profile"):
        out.append("mcp_schema_resident_until_restart")
    if web_egress(entry):
        out.append("network_egress_public_only")
    if entry.get("cost") in ("free", "pay"):
        out.append(f"provider_cost_{entry.get('cost')}")
    if entry.get("state") == "shadow":
        out.append("no_live_dispatch")
    return out or ["local_one_shot"]


def capability_card(entry: dict[str, Any]) -> dict[str, Any]:
    """Card completa Fase139: metadata curati, mai description libera.

    Direzione classe dati: il contesto puo' usare una capability solo se
    rank(contesto) <= max rank classi dichiarate, con invarianti extra
    SECRET =/> web/free e INTERNAL =/> free/public-only. Quindi public
    puo' usare tool internal-capable locali; secret non puo' usare tool
    public/internal-only ne' alcun egress web, anche pay.
    """
    declared = int(entry.get("ram_mb") or 0)
    measured = MEASURED_RAM_MB.get(str(entry.get("id")))
    return {
        "id": entry.get("id"), "level": _level(entry),
        "state": entry.get("state"), "kind": entry.get("kind"),
        "when": entry.get("when"), "command": entry.get("command"),
        "data_classes": entry.get("data_classes", []),
        "data_class_direction": "rank(context)<=max(rank(data_classes)); "
                                "secret=>not(web_egress or free); "
                                "internal=>not(free or public_only)",
        "cost": entry.get("cost"), "ram_mb": declared,
        "ram_p95_mb": max(declared, measured or 0),
        "ram_source": ("measured_pss_rss_previous_phase"
                       if measured and measured >= declared
                       else "catalog_declared_estimate"),
        "schema_tokens": int(entry.get("schema_tokens") or 0),
        "trust": _trust(entry), "privileges": _privileges(entry),
        "web_egress": web_egress(entry),
        "free_remote": entry.get("cost") == "free" and web_egress(entry),
        "gate": entry.get("gate") or "", "doc": entry.get("doc"),
        "last_test": f"evidence:{entry.get('doc')}",
        "component_owner": CATALOG_OWNER.get(str(entry.get("id")),
                                             entry.get("id")),
    }


def autonomy_class(entry: dict[str, Any]) -> str:
    """Partizione esatta A/B/C/D di ogni voce catalogo (Fase139).

    A autonomo sicuro one-shot/core; B autonomo solo shadow/plan;
    C richiede operator, restart profilo o gate esplicito; D blocked/
    excluded, mai caricabile automaticamente. Ogni id ha una classe.
    """
    state = str(entry.get("state"))
    if state in ("blocked", "excluded"):
        return "D"
    if state == "shadow":
        return "B"
    gate = str(entry.get("gate") or "").lower()
    if (entry.get("id") in PRIVILEGED
            or entry.get("kind") in ("mcp-profile", "frontend")
            or (entry.get("kind") == "mcp"
                and entry.get("id") not in CORE_IDS)
            or any(k in gate for k in (
                "gate operator", "solo operator", "override solo operator",
                "restart", "backup/restart", "apply reale",
                "registrazione operator", "push solo", "prova operator"))):
        return "C"
    return "A"


def partition(root: Path = ROOT) -> dict[str, Any]:
    """Tabella A/B/C/D generata: conteggi devono sommare al catalogo."""
    catalog = load_catalog(root / "config" / "tool-catalog.json")
    rows = []
    for entry in catalog.get("entries", []):
        card = capability_card(entry)
        rows.append({**card, "autonomy_class": autonomy_class(entry)})
    counts = Counter(r["autonomy_class"] for r in rows)
    return {
        "schema": "fangbridge.lazy-partition/1",
        "catalog_entries": len(rows),
        "counts": {k: counts.get(k, 0) for k in "ABCD"},
        "sum_ok": sum(counts.values()) == len(rows),
        "meaning": {
            "A": "autonomo sicuro core/one-shot entro admission",
            "B": "autonomo solo shadow/plan/eval, no live dispatch",
            "C": "richiede operator/restart/gate esplicito",
            "D": "blocked/excluded, mai automatico",
        },
        "rows": rows,
    }


def partition_markdown(root: Path = ROOT) -> str:
    """Tabella A-D generata completa e compatta: tutte le voci, una riga ciascuna.

    CodeWhale la include/cita senza enumerare a mano (omissioni Fase140).
    Colonne minime: id, classe, livello, stato, comando/gate sintetico.
    """
    part = partition(root)
    lines = [f"Partizione A-D generata: A{part['counts']['A']} "
             f"B{part['counts']['B']} C{part['counts']['C']} "
             f"D{part['counts']['D']} = {part['catalog_entries']} "
             f"sum_ok={part['sum_ok']}",
             "| id | classe | livello | stato | gate/comando |",
             "|---|---|---|---|---|"]
    for r in sorted(part["rows"],
                    key=lambda x: (x["autonomy_class"], x["id"])):
        gate = str(r.get("gate") or r.get("command") or "")[:70]
        gate = gate.replace("|", "/").replace("\n", " ")
        lines.append(f"| {r['id']} | {r['autonomy_class']} | "
                     f"{r['level']} | {r['state']} | {gate} |")
    return "\n".join(lines) + "\n"


def reconciliation(root: Path = ROOT) -> dict[str, Any]:
    """Riconcilia catalogo capability (76) e componenti owner (62)."""
    catalog = load_catalog(root / "config" / "tool-catalog.json")
    entries = catalog.get("entries", [])
    states = component_states(root / "config" / "component-state.json")
    catalog_ids = {str(e.get("id")) for e in entries}
    component_ids = set(states)
    catalog_only = sorted(catalog_ids - component_ids)
    component_only = sorted(component_ids - catalog_ids)
    return {
        "schema": "fangbridge.catalog-component-reconciliation/1",
        "catalog_entries": len(entries),
        "components": len(states),
        "intersection": len(catalog_ids & component_ids),
        "catalog_only_detail_capabilities": [
            {"id": i, "owner": CATALOG_OWNER.get(i, "UNMAPPED")}
            for i in catalog_only],
        "component_only_aggregates": [
            {"id": i, "aggregate": i in COMPONENT_AGGREGATES}
            for i in component_only],
        "unmapped": [i for i in catalog_only if i not in CATALOG_OWNER],
        "explanation": "catalogo=capability selezionabili; "
                       "component-state=sottosistemi owner/aggregati; "
                       "conteggi diversi sono attesi se mapping completo",
    }


def runtime_mcp_servers(root: Path = ROOT) -> tuple[list[str], str]:
    """Core-lite da mcp.json locale, fallback esempio sanitizzato CI.

    Ritorna (nomi ordinati, sorgente local|example|missing). Il locale
    personale vince; l'esempio committato contiene soli nomi server.
    """
    for rel, source in (("mcp.json", "local"),
                        ("config/examples/mcp.json", "example")):
        try:
            mcp = json.loads((root / rel).read_text(encoding="utf-8"))
            return sorted(mcp.get("servers", {})), source
        except Exception:
            continue
    return [], "missing"


def self_model(root: Path = ROOT) -> dict[str, Any]:
    """Identita' operativa generata da fonti vive, compatta (<~2k char JSON)."""
    catalog = load_catalog(root / "config" / "tool-catalog.json")
    entries = catalog.get("entries", [])
    states = Counter(str(e.get("state")) for e in entries)
    levels = Counter(_level(e) for e in entries)
    runtime_mcp, runtime_mcp_source = runtime_mcp_servers(root)
    core = [capability_card(e) for e in entries if e.get("id") in CORE_IDS]
    part = partition(root)
    recon = reconciliation(root)
    return {
        "schema": "fangbridge.self-model/1",
        "version": _hash_files(root, [
            "config/tool-catalog.json", "config/component-state.json",
            "config/budget-policy.toml", "instructions/fangbridge-core.md",
            "mcp.json"]),
        "identity": "CodeWhale agente personale operator su local-host; "
                    "FangBridge backend selettivo, non identita'",
        "git_head": _git_head(root),
        "runtime_mcp_core_lite": runtime_mcp,
        "runtime_mcp_source": runtime_mcp_source,
        "core_schema_tokens_catalog": sum(c["schema_tokens"] for c in core),
        "catalog_entries": len(entries),
        "states": dict(sorted(states.items())),
        "levels": {k: {"count": levels.get(k, 0), "meaning": v}
                   for k, v in LEVELS.items()},
        "core_cards": core,
        "autonomy_partition": {"counts": part["counts"],
                               "sum_ok": part["sum_ok"],
                               "meaning": part["meaning"]},
        "catalog_component_reconciliation": {
            "catalog_entries": recon["catalog_entries"],
            "components": recon["components"],
            "intersection": recon["intersection"],
            "catalog_only": len(recon["catalog_only_detail_capabilities"]),
            "component_only": len(recon["component_only_aggregates"]),
            "unmapped": recon["unmapped"]},
        "selector": "scripts/fang-lazy-select plan \"<bisogno>\" "
                    "--data-class internal|public|secret [--proposer llm "
                    "--request id1,id2]",
        "rules": [
            "LLM/utente propongono, admission deterministica decide",
            "max3 candidati, caricamento uno alla volta, unload dopo uso",
            "shadow mai live; blocked/excluded mai automatici",
            "profilo MCP = restart sessione, non attach mid-session provato",
            "precedenza sicurezza/sistema > operator > file > progetto > memoria > tool/web/skill",
            "SECRET mai free/web anche pay; INTERNAL mai free/public-only",
            "push/spesa/registrazioni/cancellazioni gate operator",
        ],
        "limits": [
            "modello/provider possono non essere self-visible",
            "live CLI/libreria non significa schema MCP residente",
            "TUI budget soft; hard cap solo wrapper headless",
        ],
    }


def _data_allowed(entry: dict[str, Any], data_class: str) -> bool:
    return data_allowed(entry, data_class)


def _mechanism(entry: dict[str, Any]) -> str:
    if entry.get("id") in CORE_IDS:
        return "already_in_core_lite_session"
    state, kind = entry.get("state"), entry.get("kind")
    if state == "shadow":
        return "shadow_eval_only_no_live_dispatch"
    if kind in ("mcp-profile", "mcp"):
        return "mcp_profile_requires_restart_or_direct_cli_call"
    if kind in ("cli", "library", "automation", "frontend", "tool"):
        return "one_shot_lazy_cli_or_library_then_unload"
    return "manual_gate_no_auto_load"


def admit(entry: dict[str, Any], *, data_class: str, proposer: str,
          allow_heavy: bool, used_ram: int, used_schema: int,
          max_ram_mb: int, max_schema_tokens: int) -> dict[str, Any]:
    card = capability_card(entry)
    reasons: list[str] = []
    state = str(entry.get("state"))
    if state in ("blocked", "excluded"):
        reasons.append(f"state={state}: gate prima, mai automatico")
    if not _data_allowed(entry, data_class):
        reasons.append(f"data_class={data_class} non ammessa da "
                       f"{entry.get('data_classes')}/cost={entry.get('cost')}")
    if entry.get("id") in PRIVILEGED:
        reasons.append("privilegiato/core grande: gate operator esplicito")
    ram_decision = admit_ram(card["ram_p95_mb"], used_mb=used_ram,
                             operator_gate=allow_heavy)
    # max_ram_mb esplicito resta tetto ulteriore; default dinamico RAM manager.
    if entry.get("id") not in CORE_IDS:
        if ram_decision["decision"] == "deny":
            reasons.extend(ram_decision["reasons"])
        if used_ram + card["ram_p95_mb"] > max_ram_mb:
            reasons.append(f"budget RAM piano {used_ram}+{card['ram_p95_mb']}>{max_ram_mb}")
    if (used_schema + card["schema_tokens"] > max_schema_tokens
            and entry.get("id") not in CORE_IDS):
        reasons.append(
            f"budget schema piano {used_schema}+{card['schema_tokens']}"
            f">{max_schema_tokens}")
    decision = "deny" if reasons else (
        "admit_shadow_only" if state == "shadow" else "admit_lazy_one_at_a_time")
    return {**card, "score": entry.get("score"), "decision": decision,
            "mechanism": _mechanism(entry) if not reasons else "none",
            "reasons": reasons or ["entro gate stato/classe/RAM/schema"],
            "proposer": proposer,
            "ram_decision": ram_decision,
            "unload": "chiudi processo/sessione profilo dopo uso; "
                      "registra outcome, niente residente"}


def plan(query: str, *, data_class: str = "internal", proposer: str = "user",
         requested_ids: list[str] | None = None, limit: int = 3,
         allow_heavy: bool = False, max_ram_mb: int | None = None,
         max_schema_tokens: int = 3500,
         root: Path = ROOT) -> dict[str, Any]:
    """Piano dry-run: proposta semantica o id LLM -> admission deterministica."""
    if proposer not in ("user", "llm", "router"):
        raise ValueError("proposer deve essere user|llm|router")
    catalog = load_catalog(root / "config" / "tool-catalog.json")
    by_id = {e["id"]: e for e in catalog.get("entries", [])}
    candidates: list[dict[str, Any]] = []
    unknown: list[str] = []
    if requested_ids:
        for rid in requested_ids[: max(1, min(limit, 3))]:
            if rid in by_id:
                candidates.append(dict(by_id[rid]))
            else:
                unknown.append(rid)
    else:
        candidates = search(query, data_class=data_class, limit=limit,
                            include_blocked=True, allow_heavy=True,
                            max_ram_mb=100000, max_schema_tokens=100000,
                            catalog=catalog)
    ram_budget = dynamic_budget()
    if max_ram_mb is None:
        max_ram_mb = int(ram_budget["additional_cap_mb"])
    steps: list[dict[str, Any]] = []
    used_ram, used_schema = 0, 0
    for entry in candidates:
        step = admit(entry, data_class=data_class, proposer=proposer,
                     allow_heavy=allow_heavy, used_ram=0,
                     used_schema=used_schema, max_ram_mb=max_ram_mb,
                     max_schema_tokens=max_schema_tokens)
        step["sequence_order"] = len(steps) + 1
        step["requires_unload_before_next"] = step["decision"] != "deny"
        if step["decision"] != "deny" and entry.get("id") not in CORE_IDS:
            # RAM sequenziale: picco, non somma, se unload verificato.
            used_ram = max(used_ram, step["ram_p95_mb"])
            used_schema += step["schema_tokens"]
        steps.append(step)
    for rid in unknown:
        steps.append({"id": rid, "decision": "deny", "mechanism": "none",
                      "reasons": ["id fuori catalogo curato: LLM non puo' "
                                  "inventare capability"]})
    try:
        route = intent_route(query) if query else None
    except Exception as exc:  # selector resta usabile, errore dichiarato
        route = {"error": str(exc)}
    return {
        "schema": "fangbridge.lazy-plan/1", "dry_run": True,
        "self_model_version": self_model(root)["version"],
        "query": query, "data_class": data_class, "proposer": proposer,
        "intent_route": route, "steps_one_at_a_time": steps,
        "budgets": {"ram_manager": ram_budget,
                    "max_ram_mb_additional": max_ram_mb,
                    "max_schema_tokens_additional": max_schema_tokens,
                    "peak_ram_mb_sequential": used_ram,
                    "used_schema_tokens": used_schema},
        "fallback": "resta core-lite L0; allarga solo con gate esplicito",
        "outcome_to_record": "id, decision, latency, token miss, RAM picco, "
                             "success/failure, critical flag (mai prompt/segreti)",
    }


REPORT_SECTIONS = (
    "Verdetto", "Evidenze live", "Self-model", "Formalizzazione",
    "Tabella estensioni", "Scenari", "PASS / FAIL / BLOCKED / UNKNOWN",
    "Metriche", "Decisioni per il prossimo prompt", "Conferma finale",
)
# LLM compila solo giudizi brevi; fatti/tabelle li genera codice deterministico.
JUDGMENT_SLOTS = {
    "verdetto": ("Verdetto", 90),
    "evidenze": ("Evidenze live", 120),
    "self_model": ("Self-model", 120),
    "formalizzazione": ("Formalizzazione", 180),
    "scenari": ("Scenari", 180),
    "pass_fail": ("PASS / FAIL / BLOCKED / UNKNOWN", 120),
    "decisioni": ("Decisioni per il prossimo prompt", 120),
    "conferma": ("Conferma finale", 60),
}


def _slot(name: str, judgments: dict[str, Any] | None) -> str:
    section, max_words = JUDGMENT_SLOTS[name]
    value = str((judgments or {}).get(name, "")).strip()
    if not value:
        return f"{{{{LLM:{name} max {max_words} parole}}}}"
    words = value.split()
    if len(words) > max_words:
        raise ValueError(f"giudizio {name}: {len(words)} parole > {max_words}")
    return value


def report_skeleton(root: Path = ROOT,
                    judgments: dict[str, Any] | None = None) -> str:
    """Skeleton autoanalisi deterministico Fase142.

    Chiusura integrazione senza loop token: codice genera fatti, sezioni,
    partizione completa e metriche placeholder autoritative; LLM fornisce
    solo giudizi JSON brevi. Se manca un giudizio resta placeholder visibile
    e checklist/validazione deve fallire, mai report inventato completo.
    """
    model = self_model(root)
    part = partition(root)
    recon = model["catalog_component_reconciliation"]
    levels = ", ".join(
        f"{k}={v['count']}" for k, v in model["levels"].items())
    states = ", ".join(f"{k}={v}" for k, v in model["states"].items())
    counts = part["counts"]
    lines = [
        "# Autoanalisi profonda CodeWhale — report skeleton Fase142",
        "",
        "Generato deterministicamente da FangBridge; LLM compila solo "
        "giudizi brevi. Metriche token/costo: sezione wrapper autoritativa.",
        "",
        "## Verdetto", "", _slot("verdetto", judgments), "",
        "## Evidenze live", "",
        f"- HEAD `{model['git_head']}`; self-model `{model['version']}`.",
        f"- Core-lite MCP: {', '.join(model['runtime_mcp_core_lite'])}.",
        f"- Catalogo {model['catalog_entries']} ({states}); livelli {levels}.",
        f"- Partizione A{counts['A']} B{counts['B']} C{counts['C']} "
        f"D{counts['D']} = {part['catalog_entries']}, sum_ok={part['sum_ok']}.",
        f"- Riconciliazione catalogo/componenti: {recon}.",
        "", _slot("evidenze", judgments), "",
        "## Self-model", "",
        f"- Identita': {model['identity']}.",
        "- Regole: " + "; ".join(model["rules"]) + ".",
        "- Limiti: " + "; ".join(model["limits"]) + ".",
        "", _slot("self_model", judgments), "",
        "## Formalizzazione", "",
        "- Capability card c=(id,level,state,data,cost,ram_p95,schema,"
        "trust,privileges,gate,owner).",
        "- Admission(c,ctx)=state_ok AND data_ok AND not secret_web AND "
        "ram_ok AND schema_ok AND concurrency_ok AND gate_ok.",
        "- Invarianti: shadow no live; blocked/excluded no auto; SECRET "
        "mai web/free anche pay; INTERNAL mai free/public-only; heavy "
        "uno alla volta con unload/release; MCP profile=restart.",
        "- Confidence intent non calibrata: propone, non autorizza.",
        "", _slot("formalizzazione", judgments), "",
        "## Tabella estensioni", "", partition_markdown(root).rstrip(), "",
        "## Scenari", "",
        "- Paper public: shortlist --data-class public, arXiv admitted-first.",
        "- Codice internal: core-lite/discover internal, niente free remoto.",
        "- Secret: solo locale/Pro gate, mai web/free.",
        "- Heavy: RAM admission uno alla volta; xheavy>900 gate operator.",
        "- Shadow/blocked: plan/eval o deny, mai dispatch live automatico.",
        "", _slot("scenari", judgments), "",
        "## PASS / FAIL / BLOCKED / UNKNOWN", "",
        _slot("pass_fail", judgments), "",
        "## Metriche", "",
        "UNKNOWN nel report modello; prevale sezione wrapper autoritativa "
        "appesa da fang-codewhale-budget.", "",
        "## Decisioni per il prossimo prompt", "",
        _slot("decisioni", judgments), "",
        "## Conferma finale", "", _slot("conferma", judgments), "",
    ]
    return "\n".join(lines) + "\n"


def validate_report_skeleton(text: str) -> dict[str, Any]:
    """Checklist deterministica: sezioni, placeholder, tabella completa."""
    missing = [s for s in REPORT_SECTIONS if s not in text]
    placeholders = re.findall(r"\{\{LLM:[^}]+\}\}", text)
    part = partition()
    table_rows = text.count("\n| ") - 1  # meno header tabella
    return {
        "ok": not missing and not placeholders
              and table_rows == part["catalog_entries"],
        "missing_sections": missing,
        "placeholders": placeholders,
        "table_rows": table_rows,
        "catalog_entries": part["catalog_entries"],
    }
