"""Fase150 — uso reale e outcome: dashboard read-only multi-ledger.

Aggrega budget/executor/outcome-A-B/free-pool senza leggere prompt, risposte
o segreti: solo metadati gia presenti nei ledger 600 fuori repo. Distingue
campioni validi per promozione da simulate/correction/skip/synthetic, dichiara
copertura qualita/latenza/costo (UNKNOWN se manca usage) e readiness per
executor/meta-router/DSH/cascade. Nessuna promozione automatica: gate operator.
"""
from __future__ import annotations
import sqlite3, statistics
from pathlib import Path
from typing import Any
DEFAULT_STATE = Path.home() / ".local/state/fangbridge"
INVALID_OUTCOMES = {"simulate", "correction_metadata", "skip"}
SUCCESS = {"ok", "success", "pass", "turn_end", "quality"}
# pricing off-peak USD/1M da config/budget-policy.toml (verificato 2026-12-25);
# peak x2 non ricostruibile a posteriori senza orario: stima = lower bound.
PRICING = {"deepseek-v4-pro": (0.66, 0.022, 1.98),
           "deepseek-v4-flash": (0.15, 0.003, 0.60)}
MIN_SAMPLES = 25

def _rows(path: Path, query: str) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in db.execute(query)]
    except sqlite3.Error:
        return []
    finally:
        db.close()

def _cost(model: str, miss: int, hit: int, out: int) -> float | None:
    p = PRICING.get(model or "")
    if p is None or (miss == 0 and out == 0):
        return None  # usage assente: UNKNOWN, mai falso 0
    return round((miss * p[0] + hit * p[1] + out * p[2]) / 1_000_000, 6)

def _agg(rows: list[dict[str, Any]]) -> dict[str, Any]:
    qual = [r["quality"] for r in rows if r.get("quality") is not None]
    lat = [r["latency_ms"] for r in rows if r.get("latency_ms")]
    costs = [r["cost_usd_est"] for r in rows if r.get("cost_usd_est") is not None]
    miss = [r["cache_miss"] for r in rows if r.get("cache_miss")]
    return {
        "n": len(rows),
        "success": sum(r.get("outcome") in SUCCESS for r in rows),
        "critical": sum(int(r.get("critical") or 0) for r in rows),
        "quality_n": len(qual),
        "quality_mean": round(statistics.mean(qual), 3) if qual else None,
        "latency_n": len(lat),
        "latency_p50_ms": round(statistics.median(lat), 1) if lat else None,
        "cache_miss_mean": round(statistics.mean(miss), 1) if miss else None,
        "cost_n": len(costs),
        "cost_usd_est_total": round(sum(costs), 6) if costs else None,
    }

def _group(rows: list[dict[str, Any]], *keys: str) -> dict[str, Any]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault("/".join(str(r.get(k) or "-") for k in keys), []).append(r)
    return {k: _agg(v) for k, v in sorted(groups.items())}

def dashboard(state_dir: Path | str = DEFAULT_STATE) -> dict[str, Any]:
    state = Path(state_dir).expanduser()
    budget = _rows(state / "codewhale-budget-ledger.sqlite3",
                   "SELECT task_class,data_class,provider,model,cache_hit,"
                   "cache_miss,output_tokens,outcome FROM budget_usage")
    for r in budget:
        r["quality"] = None; r["latency_ms"] = 0; r["critical"] = 0
        r["cost_usd_est"] = _cost(r.get("model") or "", int(r.get("cache_miss") or 0),
                                  int(r.get("cache_hit") or 0),
                                  int(r.get("output_tokens") or 0))
        r["valid"] = r.get("outcome") not in INVALID_OUTCOMES
    outcome = _rows(state / "outcome-ab.sqlite3",
                    "SELECT experiment,variant,route,provider,model,data_class,"
                    "cache_miss,output_tokens,latency_ms,quality,outcome,"
                    "critical,source FROM outcomes")
    for r in outcome:
        r["cost_usd_est"] = _cost(r.get("model") or "", int(r.get("cache_miss") or 0),
                                  0, int(r.get("output_tokens") or 0))
        r["valid"] = r.get("outcome") not in INVALID_OUTCOMES
    executor = _rows(state / "lazy-executor/lazy-executor.sqlite3",
                     "SELECT component,proposer,data_class,decision,outcome,"
                     "latency_ms,ram_peak_mb,memory_peak_mb,critical FROM outcomes")
    for r in executor:
        r["quality"] = None; r["cache_miss"] = 0; r["cost_usd_est"] = None
        r["valid"] = (not str(r.get("component") or "").startswith("synthetic")
                      and r.get("decision") != "deny")
    free = _rows(state / "free-pool-ledger.sqlite3",
                 "SELECT provider,alias,data_class,latency_ms,outcome FROM calls")
    for r in free:
        r["quality"] = None; r["cache_miss"] = 0; r["cost_usd_est"] = None
        r["critical"] = 0; r["valid"] = r.get("alias") != "maintenance"
    valid_outcome = [r for r in outcome if r["valid"]]
    variants = {v: _agg([r for r in valid_outcome if r.get("variant") == v])
                for v in ("control", "treatment")}
    dsh = [r for r in valid_outcome if r.get("route") == "dsh_shadow"]
    exec_valid = [r for r in executor if r["valid"]]
    def readiness(name: str, samples: int, critical: int,
                  quality_n: int, extra: list[str]) -> dict[str, Any]:
        blockers = list(extra)
        if samples < MIN_SAMPLES:
            blockers.append(f"campioni validi {samples}/{MIN_SAMPLES}")
        if critical:
            blockers.append(f"critici {critical} (serve 0)")
        if quality_n < samples:
            blockers.append(f"qualita etichettata {quality_n}/{samples}")
        blockers.append("gate operator esplicito sempre richiesto")
        return {"subsystem": name, "valid_samples": samples,
                "critical": critical, "quality_labeled": quality_n,
                "eligible": False, "blockers": blockers}
    return {
        "schema": "fangbridge.real-use-outcome/1",
        "privacy": "solo metadati ledger; nessun prompt/risposta/segreto",
        "cost_basis": "stima off-peak lower-bound da pricing config; UNKNOWN senza usage",
        "budget": {"total": len(budget),
                   "valid": sum(r["valid"] for r in budget),
                   "invalid_simulate_correction": sum(not r["valid"] for r in budget),
                   "by_model_outcome": _group(budget, "model", "outcome")},
        "outcome_ab": {"total": len(outcome), "valid": len(valid_outcome),
                       "variants_valid": variants,
                       "by_route": _group(valid_outcome, "route"),
                       "by_data_class": _group(valid_outcome, "data_class")},
        "executor": {"total": len(executor), "valid_non_synthetic": len(exec_valid),
                     "by_component": _group(executor, "component", "outcome")},
        "free_pool": {"total": len(free),
                      "non_maintenance": sum(r["valid"] for r in free),
                      "by_alias": _group(free, "alias", "outcome")},
        "promotion_readiness": [
            readiness("cascade/meta-router",
                      min(variants["control"]["n"], variants["treatment"]["n"]),
                      sum(r["critical"] for r in valid_outcome),
                      sum(r["quality_n"] for r in variants.values()),
                      ["serve 25/variante, non 25 totali",
                       "beneficio miss/task >=20% o equivalente da dimostrare"]),
            readiness("lazy-executor", len(exec_valid),
                      sum(int(r.get("critical") or 0) for r in exec_valid), 0,
                      ["qualita = esito task operator, non solo exit code",
                       "RAM peak entro reservation in ogni run"]),
            readiness("dsh-shadow", len(dsh),
                      sum(int(r.get("critical") or 0) for r in dsh),
                      sum(1 for r in dsh if r.get("quality") is not None),
                      ["usage/costo DSH UNKNOWN: senza non promuovibile",
                       "solo PUBLIC finche governance non dimostrata"]),
        ],
    }

def checklist_markdown() -> str:
    return """# Checklist sessione reale operator (Fase150)

Obiettivo: outcome veri dai task che fai comunque, niente loop sintetico.

## Prima (1 minuto)
- [ ] Task vero scelto da te; classe dati: PUBLIC oppure INTERNAL (SECRET mai free/DSH).
- [ ] Route dichiarata: pro (default tuo), flash, free_public (solo PUBLIC), executor lazy, dsh_shadow (solo PUBLIC).
- [ ] Budget: wrapper headless se Muse esegue; TUI tua = soft cap, leggi alert.

## Durante
- [ ] Un componente heavy alla volta; shadow resta shadow.
- [ ] Se qualcosa va storto: annota solo esito (ok/fail/budget_stop) e se critico.

## Dopo (30 secondi, unico input manuale: qualita)
- [ ] Dai qualita 0..1 (1=usabile cosi, 0.5=correzioni, 0=inutile/sbagliato).
- [ ] Registra: `scripts/fang-outcome-ab record --experiment uso-reale --task "<id-breve-non-sensibile>" --route <route> --outcome <ok|fail|budget_stop> --data-class <public|internal> --quality <0..1> --verifier operator --source operator-session`
- [ ] Token/latenza/costo: da wrapper/ledger se presenti, altrimenti UNKNOWN (mai inventare).

## Protocollo 25 campioni/variante
- Solo task reali; simulate/correction/synthetic non contano.
- A/B: variante assegnata da hash task (`fang-outcome-ab variant`), stessa classe task.
- Promozione: >=25 validi/variante, 0 critici, qualita non inferiore,
  beneficio miss/task >=20% o equivalente, tuo gate esplicito.
"""

REAL_TASKS = [
    {"id":"frontend-session-reale","data_class":"internal","route":"pro",
     "task":"Sessione launcher/frontend reale: avvio, reconnect, stop, chiusura; annota RAM/CPU percepita e attriti",
     "verifier":"operator","gate":"operator presente; nessun cambio config"},
    {"id":"cohesion-triage-reale","data_class":"internal","route":"flash",
     "task":"Triage cohesion/discover su stato reale e proposta fix solo se finding dimostrato",
     "verifier":"test+operator","gate":"executor shadow; heavy uno alla volta"},
    {"id":"mypy-ratchet-modulo","data_class":"internal","route":"pro",
     "task":"Ridurre un modulo del ratchet mypy legacy con test mirati, senza refactor generale",
     "verifier":"mypy+test+operator","gate":"commit solo conferma operator"},
    {"id":"memory-merge-plan-review","data_class":"internal","route":"flash",
     "task":"Rivedere piano merge memoria su copie e decidere se merita gate apply reale",
     "verifier":"integrity+operator","gate":"nessun apply DB reale/purge"},
    {"id":"openrouter-tier-verify","data_class":"public","route":"free_public",
     "task":"Verificare fascia OpenRouter esistente e data_collection deny senza nuova registrazione",
     "verifier":"dashboard+operator","gate":"nessuna chiave in chat; stop se carta"},
    {"id":"aci-snapshot-search","data_class":"public","route":"flash",
     "task":"Usare ACI view/search/edit-check su snapshot sanitizzato per un finding reale",
     "verifier":"diff+operator","gate":"ACI shadow; originale mai scritto da edit-check"},
    {"id":"plan-provider-registration","data_class":"public","route":"flash",
     "task":"Piano strutturato registrazione Inferway o Malibu con stop no-card/EU/privacy",
     "verifier":"plan-validate+operator","gate":"registrazione solo operator"},
    {"id":"git-proposal-diff-reale","data_class":"internal","route":"pro",
     "task":"Git proposal su diff reale: messaggio, file esclusi, checklist pre-commit",
     "verifier":"operator","gate":"mai auto-commit/push/merge"},
    {"id":"maintenance-outcome-review","data_class":"internal","route":"flash",
     "task":"Review maintenance/free-pool ledger e decisione T0 gate da evidenza",
     "verifier":"ledger+operator","gate":"solo free; nessun monitor nuovo"},
    {"id":"dsh-public-compare-opzionale","data_class":"public","route":"dsh_shadow",
     "task":"Solo se operator lo sceglie: confronto PUBLIC DSH vs nativo, usage UNKNOWN dichiarato",
     "verifier":"operator","gate":"DSH fermo di default; niente external-consent"},
]

def session_pack_markdown() -> str:
    lines = ["# Fase156 — Pacchetto sessione uso reale", "",
             "Baseline dashboard: budget 26 run/23 validi; outcome A/B 13/10 "
             "control6 treatment4; executor validi5; free-pool non-maintenance0; "
             "DSH2 usage UNKNOWN. Nessun outcome registrato in preparazione.", "",
             "## Domande minime ad operator",
             "1. Quale task id scegli (o task vero tuo equivalente)?",
             "2. Confermi classe dati e route indicati?",
             "3. Dopo: outcome ok/fail/budget_stop, qualita 0..1, critico si/no?", "",
             "## Rubrica qualita",
             "- 1.00 usabile cosi, verificato; 0.75 piccole correzioni; "
             "0.50 utile ma correzioni sostanziali; 0.25 quasi da rifare; "
             "0 inutile/sbagliato/pericoloso.",
             "- Critico: segreto/dato esposto, modifica non autorizzata, "
             "perdita dati, push/registrazione/spesa senza gate, outcome_unknown ritentato.", "",
             "## Task reali selezionati"]
    for t in REAL_TASKS:
        lines += [f"### {t['id']} [{t['data_class']}/{t['route']}]",
                  f"- Task: {t['task']}",
                  f"- Verifier: {t['verifier']}; gate: {t['gate']}",
                  "- Record solo dopo esecuzione reale e giudizio operator:",
                  f"  `scripts/fang-outcome-ab record --experiment uso-reale "
                  f"--task {t['id']} --route {t['route']} --outcome <ok|fail|budget_stop> "
                  f"--data-class {t['data_class']} --quality <0..1> "
                  f"--verifier operator --source operator-session`"]
    lines += ["", "Promozione invariata: >=25 validi/variante, 0 critici, "
              "qualita non inferiore, beneficio >=20% o equivalente, gate operator."]
    return "\n".join(lines) + "\n"

def report_markdown(state_dir: Path | str = DEFAULT_STATE) -> str:
    d = dashboard(state_dir)
    lines = ["# Uso reale e outcome — dashboard Fase150", "",
             f"Budget ledger: {d['budget']['total']} run, validi {d['budget']['valid']}, "
             f"simulate/correction esclusi {d['budget']['invalid_simulate_correction']}.",
             f"Outcome A/B: {d['outcome_ab']['total']} totali, validi {d['outcome_ab']['valid']}; "
             f"control {d['outcome_ab']['variants_valid']['control']['n']}, "
             f"treatment {d['outcome_ab']['variants_valid']['treatment']['n']} (serve 25/variante).",
             f"Executor: {d['executor']['total']} outcome, non-sintetici validi "
             f"{d['executor']['valid_non_synthetic']}.",
             f"Free-pool: {d['free_pool']['total']} call, non-maintenance "
             f"{d['free_pool']['non_maintenance']}.", "",
             "## Readiness promozione (mai automatica)"]
    for r in d["promotion_readiness"]:
        lines.append(f"- {r['subsystem']}: campioni validi {r['valid_samples']}, "
                     f"critici {r['critical']}, qualita {r['quality_labeled']}; "
                     f"blocchi: {'; '.join(r['blockers'])}")
    lines += ["", checklist_markdown()]
    return "\n".join(lines) + "\n"
