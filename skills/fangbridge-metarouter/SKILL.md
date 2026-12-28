---
name: fangbridge-metarouter
description: Meta-router ibrido FangBridge shadow - scopri e usa capability Atlas (tool MCP, skill, provider, shadow/opt-in) con gate operator e classe dati. Usa quando il task richiede una capacita non residente in core-lite o chiede limiti/stato/attivazione di tool shadow/opt-in.
---

# FangBridge meta-router (shadow, Fase175)

Entrypoint leggero: questa skill + MCP `fangbridge-metarouter`
(5 tool, profilo `metarouter` esplicito, mai core-lite/default).
Fallback canonico sempre disponibile: CLI `scripts/fang-capability
search|show|plan|use|status` (stessa admission Atlas).

## Workflow
1. `fang_search {q}` — max3 card, mai elenco/schema totale.
2. `fang_show {id}` — limiti, gate, RAM/schema, classe dati, doc.
3. `fang_plan {id, data_class, scope=task, operator_ok}` — admission
   prima di ogni uso; leggi decision/reasons/fallback.
4. `fang_use {id, data_class, scope, operator_ok, args, timeout}` —
   solo allowlist Atlas, args[0]=query/espressione, output cappato.
5. `fang_status` — conteggi/sessione/promozione (sempre none).

## Quando NON usarlo
Task semplici o gia coperti da core-lite/tool residenti: la via
originale vince, niente search/plan rituale. Niente meta-router per
shell libera, comandi arbitrari, push/spesa/registrazioni/cancellazioni
(gate operator separati) o per aggirare un blocked.

## Regole
- Shadow/opt-in: solo richiesta esplicita operator (`operator_ok=true`),
  scope `task` default, `session` solo se dichiarato. Nessuna
  promozione automatica a default/live.
- Full-access esplicito operator riduce attrito locale ma non promuove
  shadow/opt-in, non espone segreti e in questo server non sostituisce
  `operator_ok` per singolo use.
- SECRET mai web/free/skill terze; segreti mai in args/log/output,
  solo per nome dai processi. INTERNAL mai free/public-only.
- Blocked/excluded: spiega gate e fallback dal plan, mai dispatch,
  mai retry automatico su timeout/outcome_unknown.
- MCP aggiuntivi oltre questo entrypoint: profilo + restart assistito
  checkpoint/ritorno core-lite; attach mid-session non dimostrato.
- Rollback: rimuovi entry dal profilo `metarouter` (o torna core-lite)
  e restart; la CLI Atlas resta funzionante.
## Pacing (Fase177, anti-discovery)
- I 5 tool NON sono nel registry funzioni dichiarato: nomi reali
  catalogo `mcp_fangbridge-metarouter_fang_search|show|plan|use|status`.
  Invocali via execute_tools `tools.call(nome, args)` in UN batch,
  MAI discovery list/describe/search per trovarli (Fase177: nomi
  senza prefisso = 2 turni/tool sprecati + cap miss superato).
- id noto dal prompt/card: salta fang_search; fang_plan solo se
  admission dubbia, poi fang_use. Batch: chiamate indipendenti
  nello stesso turno (gather), max 1 search per task batch.
- Budget tool per turno: riserva chiamate per use, non per ricerca.
  Se un use fallisce per args, correggi args una volta, niente
  nuova discovery.
- Template fang_use esatti (operator_ok=true solo se operator lo chiede):
  - wolfram-public {data_class:"public",args:["integrate x^2"]}
  - sympy-local {data_class:"internal",args:["simplify","x+x"]}
    operazioni: simplify|factor|expand|solve|diff|integrate|series|limit; esponenti ** mai ^ (es. factor x**2-1)
  - git-proposal {data_class:"internal",args:[]}
  - plan-act-structured {data_class:"internal",args:["<json piano>"]}
  - arxiv-subset {data_class:"public",args:["<query>"]}
  - serena-readonly: blocked, fang_plan per gate/fallback, mai use.
