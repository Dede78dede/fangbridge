# Schede esperimento integrazioni approvate

Formato comune: ipotesi, baseline, trigger, sicurezza, metriche, promozione, rollback, revisione.

## rtk-2026-12
- Ipotesi: riduce output shell senza aumentare riesecuzioni.
- Baseline: stessi comandi grezzi su repo/task comparabili.
- Trigger: git status/log/diff --stat, ls/tree/find limitato, rg limitato, pytest/ruff mirati.
- Sicurezza: OSS pinnato, telemetria off, recall non abilitato, gate L1 sul comando originale, niente segreti/log grezzi/pipeline complesse.
- Metriche: byte grezzi/compressi, riesecuzioni, dettagli persi, latenza, successo task.
- Promozione: output target -40%, zero dettagli critici persi, riesecuzioni <= baseline.
- Rollback: rimuovere ~/.local/bin/rtk e riferimenti skill/docs; nessun dato migrato.
- Revisione: 20 sessioni o 1 settimana.

## context7-2026-12
- Ipotesi: docs libreria versionate riducono retry API obsolete.
- Baseline: ricerca web ufficiale mirata.
- Trigger: libreria/framework + versione/API/migrazione/deprecazione.
- Sicurezza: profilo web opt-in, query minimizzate, chiave solo wrapper segreti nominata, output terzo non fidato, verifica ufficiale decisioni critiche.
- Metriche: chiamate/quota, cache ID, utili/errate, retry evitati, token docs, query sensibili zero.
- Promozione: >=70% utili, quota free sufficiente, nessun aumento netto token/retry.
- Rollback: rimozione profilo web, revoca chiave, cache ID cancellabile.
- Revisione: 2 settimane. Blocco: CONTEXT7_API_KEY assente.

## sympy-z3-hypothesis
- Ipotesi: verificatori deterministici migliorano stato epistemico Kaprekar/simbolico.
- Sicurezza: parser AST/grammar ristretta, mai sympify/parse_expr libero, timeout/memoria, env senza segreti, Hypothesis invarianti dominio dichiarato.
- Promozione: casi noti 100%, negativi zero exec, p95 ordinario <2s.
- Rollback: rimozione profilo matematica.
- Esito Fase 32 (2026-12-21): installato profilo matematica (sympy ristretto
  8 tool + z3 2 tool + epistemic), casi noti 100%, negativi zero exec,
  classify width5 1,45s, controesempio reale x=-9, contratto 96/96.
  Revisione: uso reale in sessione (chiamate/timeout/rifiuti), poi promozione
  definitiva o consolidamento venv Z3 dedicato (decisione operator).

## promptfoo-bubblewrap
- Ipotesi: eval riproducibili e sandbox reale riducono regressioni/fughe.
- Sicurezza: dataset sintetici, budget chiamate, sandbox home invisibile/rete off/workspace temp.
- Promozione: trigger/gate regressioni verdi; lettura home/rete/scrittura fuori workspace bloccate.
- Rollback: rimozione config eval/profili sandbox.
- Esito Fase 34 (2026-12-21): Bubblewrap attivo opt-in
  (`scripts/fang-sandbox`, fail-closed, fughe rete/fs/env bloccate,
  smoke MCP reale); eval 35/35 con runner locale equivalente.
  Promptfoo non installato (0.128.0: 36,5 MB unpacked + dipendenze
  pesanti/telemetria, RAM local-host limitata): config generata pronta,
  blocco in REGISTRO-SCARTI. Fix gate rm da eval. Revisione: uso reale
  sandbox su MCP sperimentali; Promptfoo solo fuori local-host/finestra
  dedicata con riverifica dimensione.

## task-observer
- Ipotesi: osservazioni revisionabili riducono correzioni ripetute.
- Sicurezza: log locale 700/600, redazione, nessuna auto-modifica, approvazione operator.
- Promozione: >=30% azionabili, review <15 min/settimana, >=3 miglioramenti utili.
- Rollback: disattiva skill, archivia log.

## serena-readonly
- Ipotesi: semantica LSP batte codebase-memory su refactor/riferimenti.
- Sicurezza: interfaccia tools mai REPL, read-only, dashboard/reporting/memoria/shell off.
- Promozione: benchmark 10-15 task token/errori migliori, zero modifiche filesystem.
- Rollback: rimozione profilo e .serena prova con approvazione.
- Esito Fase 38 (2026-12-22): non installata, blocco registrato.
  Assente con uv/uvx/pyright; catena ufficiale uv+CPython 3.13+
  32 dep pinnate+pyright via uvx, download verificato >=36,8 MB
  (transitive/CPython esclusi) su RAM 3,4 GB/swap 93%, precedente
  Promptfoo Fase 34. Sicurezza: tools mai REPL (read_only non
  limita REPL v2), dashboard/reporting/memoria/shell off.
  Baseline codebase-memory: 14 task 13/14 corretti 1 parziale,
  mediana ~849 token stimati/task, RSS 26 MB, indice fast
  5,94 s/486 MB picco (docs/58, script benchmark riproducibile).
  Revisione: finestra dedicata/macchina esterna, stessi task.

## lean-lsp
- Ipotesi: prova formale e verifica assiomi aggiungono capacità epistemica nuova.
- Sicurezza: progetto minimo pinnato, read-only prima, build/run/search con gate, ricerche remote query minimizzate.
- Promozione: lemma utile, niente sorryAx, RAM/tempo accettabili.
- Rollback: rimozione profilo, progetto resta file ordinario.
- Esito Fase 39 (2026-12-22): server MCP minimo implementato
  (7 tool, read-only diagnostics/goals/hover via LSP effimero,
  build/run/search gate chiusi + L1 ask, search solo locale),
  progetto lean-minimal pinnato v4.30.0 senza Mathlib, trigger
  matematica A potential. Toolchain assente e non installata:
  download ufficiale ~0,5 GB su RAM 3,4 GB/swap 95% (precedenti
  Fasi 34/38 a ~37 MB); backend_unavailable onesto, protocollo
  LSP verificato via mock, lemma/assiomi NON verificati.
  Revisione: finestra dedicata/macchina esterna, misura RAM,
  diagnostics zero sorry, #print axioms senza sorryAx, lemma
  utile vs SymPy/Z3; promozione solo allora (docs/59).

## otel-marimo-ortools
- OTel: schema export versionato da JSONL, zero contenuti sensibili.
- marimo: notebook .py Kaprekar riproducibili, bind localhost, AI esterna off.
- OR-Tools: modelli schema tipizzato, timeout/gap dichiarati, profilo opt-in.
- Promozione: uso reale e metriche migliori baseline; rollback rimozione pacchetti/config.
- Esito Fase 41 (2026-12-22): OTel export JSONL off-by-default
  attivo (ADR 0012, docs/61).
- Esito Fase 42 (2026-12-22): marimo/OR-Tools NON installati
  (wheel 38,6/29,8 MB + dipendenze, RAM 3,4 GiB); notebook Kaprekar
  .py con fallback stdlib (width4 esaustivo: 6174 bacino
  9990/10000, max 7 passi) e solver B&B esatto con gap/timeout
  dichiarati + path CP-SAT mock-verificato, MCP experimental in
  matematica, extra opt-in pinnati (ADR 0013, docs/62). Revisione:
  uso reale notebook/solver; installazione solo finestra dedicata
  con misura RAM e confronto vs baseline stdlib.

## dspy-rag-llamacpp
- DSPy offline: dataset anonimizzato, holdout, budget rigido, zero errori critici D/F/G.
- RAG Kaprekar: manifest, FTS5+simboli baseline, vettori solo se battono baseline, citazioni/stato sempre.
- llama.cpp: benchmark micro-task contro Ollama; scarto se non vince chiaramente.
- Rollback: artefatti/indici derivati archiviati, corpus/config intatti.

- Esito Fase 45 (2026-12-22): RAG Kaprekar FTS5+simboli attivo
  profilo matematica, manifest 18 file/253 chunk, recall@5
  0,9667 (29/30 authored dichiarate, plain pari miss diverso),
  citazioni/stato sempre, indice in memoria read-only.
  sqlite-vec/vettori NON adottati (assenti/pesanti, ADR 0014):
  riattivazione solo se battono baseline stesso gate. Report docs/65.

- Esito Fase 46 (2026-12-22): llama.cpp benchmark stessi pesi
  qwen2.5:0.5b, 8 micro-task sintetici, gate dichiarato prima.
  Ollama 0/8 memory-guard (379,7 vs 284,3 MiB); llama 5/8,
  mediana warm 16,99 s/task, picco RSS 206 MB. Gate non passato:
  scarto runtime registrato, artefatto offline riproducibile
  (ADR 0015, docs/66). Revisione: solo con RAM >=~1 GB entrambi
  i runtime stesso gate, o modello acc>=7/8 e mediana<=5 s su local-host.
Riprova RAM libera post-riavvio: Ollama 3/8 mediana 4,71 s,
  llama 5/8 mediana 10,28/6,37 s (2/4 thread): scarto confermato.

- Esito Fase 47 (2026-12-22): pulseengine Rust prototipo fuori repo
  (D1), 4 tool read-only, gate avvio <50 ms / RSS <15 MB superato:
  3,213 ms / 2,416 MB vs baseline Python 85,967 ms / 12,730 MB,
  parita' 5/5 (30 run alternati). Nessuna wiring; promozione
  decisione operator Fase 48 (ADR 0016, docs/67).
