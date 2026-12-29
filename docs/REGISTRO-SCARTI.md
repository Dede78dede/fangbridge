# Registro scarti — revisione finale

Ogni elemento scartato/non promosso resta qui con motivo, evidenza, riattivazione. Aggiornare a ogni lotto/fase. Revisione finale operator prima di eliminazioni definitive.

## Sistemi/demoni/gateway (Fasi 6-18)

| Elemento | Motivo/evidenza | Stato | Riattivazione/revisione |
|---|---|---|---|
| OpenFang demone/agenti | 34/36 agenti provider lmstudio irraggiungibile, uso zero, integrazione nulla | Spento riattivabile, archivio consultabile 9.925 memories | enable unit; solo caso d'uso nominato |
| unified-gateway, metaorch (deprecated Fase14) | Duplicati routing/orchestrazione | Catalogo deprecated, fuori profilo | Confronto A/B vs meta-router |
| unified-memory | Duplicato tier memoria, scelto memory-full | Deprecated | Solo se Engram/memory-full insufficienti |
| fangbridge-gateway/memory/autostart stdio-daemon | Mismatch modello, morti al boot, provider 4201 fantasma | Disabilitati, provider rimosso | Wrapper HTTP dedicato con criteri |
| orchestrator/ollama user loop | Restart loop migliaia, binario assente | Disabilitati/masked, sentinel corretto | Mai senza fix causa |
| tui-bridge/websocket/batch | Uso reale zero, bridge costo alto; operator: solo Engram+idle | Stop+disable riattivabili | enable unit se dashboard/batch servono |
| hands/metaorch/autonomy runtime | Duplicano subagenti/Fleet nativi CodeWhale | Pattern in skill fangbridge-subagents | Caso d'uso non coperto da nativo |
| skills terze in git | 278 skill, 0 LICENSE, provenienza terza | Archivio fuori repo+manifest, originali su disco | Verifica licenza o decisione operator |

## Server sperimentali non promossi (categoria F/G)

| Server | Categoria | Contratto | Motivo | Revisione |
|---|---|---|---|---|
| fangbridge-a2a | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-balance-manager | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-consciousness | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-debate | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-dynamic-model | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-edge-mode | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-fireforget | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-hands | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-hands-proactive | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-learned-router | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-metacontroller | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-metaorch | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-openfang-bridge | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-plugin-mgr | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-semantic-router | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-unified | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge-unified-gateway | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| fangbridge_hands_delegate | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| picoclaw-agent | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |
| zeroclaw-gateway | F duplicato/non promuovere | pass | Duplicazione orchestrazione, incoerenza policy, superficie. | Caso d'uso nominato, A/B vs nativo/meta-router, retest contratto/tool |

## Altri non promossi da lotti 1-2

- Privilegiati D e nicchia E in CLASSIFICA-99-SERVER.md non sono scarti definitivi: opt-in con gate/misura, revisione finale dopo uso reale.
- chrome-devtools: fail timeout, non integrabile così com'è.


## Fase 23 F/scarti/residui (20261221-184732)

Promossi dopo test tool reali: fangbridge-codebase-map, fangbridge-doc-converter, fangbridge-engram-knowledge, fangbridge-export, fangbridge-hotreload, fangbridge-logging, fangbridge-master-index, fangbridge-mega-health, fangbridge-os, fangbridge-policy, fangbridge-sandbox, fangbridge-security-scan, fangbridge-snapshot, fangbridge-web-utils, fangbridge_auto_audit, fangbridge_auto_discovery, fangbridge_embed_wasm, fangbridge_rate_limiter, fangbridge_wikillm. Profilo sperimentale svuotato: residuo 0.

Esclusi (31), rimossi da profili attivi, catalogo _status=excluded, riattivazione solo caso d'uso nominato + retest tool reale:

- `fangbridge-a2a`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-auto-debug`: tool unico richiede Ollama, nessun read-only sicuro verificato.
- `fangbridge-balance-manager`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-code-agent`: code_find_refs/code_hotspot internal error.
- `fangbridge-compose`: compose_patterns unknown pattern, valore non dimostrato.
- `fangbridge-consciousness`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-debate`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-decide`: fang_decide errore provider/no output valido.
- `fangbridge-doctor`: doctor timeout 30s (già Fase20).
- `fangbridge-dynamic-model`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-edge-mode`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-fireforget`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-hands`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-hands-proactive`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-learned-router`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-metacontroller`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-openfang-bridge`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-playbooks`: unico tool export_all scrittura, duplicato playbook su disco.
- `fangbridge-plugin-mgr`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-rag`: rag_query collection vuota, duplicato codebase-memory/Engram.
- `fangbridge-semantic-router`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-unified`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge-writer`: richiede JULES_API_KEY non verificata senza segreti (Fase21).
- `fangbridge_embed_onnx`: ONNX not available.
- `fangbridge_hands_delegate`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `fangbridge_memory_extractor`: cross_cache internal error.
- `fangbridge_wikillm_bridge`: duplicato wikillm promosso + wiki_create scrittura.
- `github-backup`: unico tool scrive su GitHub, nessun read-only sicuro (Fase21).
- `picoclaw-agent`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.
- `telegram_bot`: internal error, duplicato telegram-gateway (Fase21).
- `zeroclaw-gateway`: categoria F duplicato orchestrazione/router/gateway; coperto da CodeWhale nativo/meta-router.

Hook legacy pre-turn.sh/post-turn.sh: non registrati in config CodeWhale, esclusi (sostituiti da hook Python registrati). Timer not-found gemini/switch/sync: esclusi, nessuna unit. Script repo non integrati: registrati in report Fase23, restano utility manuali fuori config.

## Fase 26
Nessun nuovo scarto: pulizia sicura e fix F821 senza esclusioni aggiuntive.

## Fase 28 (2026-12-21)
- WebUI FangBridge: disattiva su decisione operator. Nessuna unit/autostart presente, porta 8080 chiusa. Default bind loopback 127.0.0.1 nel codice/config; override FB_WEBUI_HOST. Riattivazione: installare uvicorn nel venv, PYTHONPATH=src python -m fangbridge.webui.server. Revisione finale con operator.


## Fase 30 — file MCP legacy/manuali/demoni fuori catalogo

57 file `mcp-servers/fangbridge_*.py` non registrati in core/catalogo/profili, verificati in Fase 30: restano su disco come legacy/manuali o demoni spenti (dashboard/websocket/tui-bridge), non proposti dal meta-router. Riattivazione: registrare in catalogo con profilo e test contratto prima dell'uso.

`fangbridge_agent_bridge`, `fangbridge_agent_spawner`, `fangbridge_autonomous_executor`, `fangbridge_background_launcher`, `fangbridge_briefing_md`, `fangbridge_cache_warmer`, `fangbridge_capabilities`, `fangbridge_cli_orchestrator`, `fangbridge_codewhale_analyst`, `fangbridge_codewhale_bridge`, `fangbridge_coherence_checker`, `fangbridge_contract_v2`, `fangbridge_cross`, `fangbridge_cross_level`, `fangbridge_dashboard`, `fangbridge_decision_engine`, `fangbridge_distillation`, `fangbridge_error_analyzer`, `fangbridge_gateway_proxy`, `fangbridge_gateway_proxy_v2`, `fangbridge_gateway_proxy_v3`, `fangbridge_hands`, `fangbridge_hands_ensemble`, `fangbridge_health`, `fangbridge_log_analyzer`, `fangbridge_marag`, `fangbridge_mcp_diag`, `fangbridge_mcp_logger`, `fangbridge_memory_consolidation`, `fangbridge_memory_thin`, `fangbridge_ollama_background`, `fangbridge_orchestrator`, `fangbridge_orchestrator_manager`, `fangbridge_pipelines`, `fangbridge_planner`, `fangbridge_precompute`, `fangbridge_predictive`, `fangbridge_predictive_prefetch`, `fangbridge_proc`, `fangbridge_provider_health`, `fangbridge_quota_optimizer`, `fangbridge_router_thin`, `fangbridge_secrets`, `fangbridge_security`, `fangbridge_self_healing`, `fangbridge_sentinel`, `fangbridge_sequential`, `fangbridge_session`, `fangbridge_skill_activator`, `fangbridge_skill_detector`, `fangbridge_skill_orch`, `fangbridge_skill_registry`, `fangbridge_tui_bridge`, `fangbridge_tui_live`, `fangbridge_turn_briefing`, `fangbridge_websocket`, `fangbridge_zeromcp_demo`

## Fase 32 (2026-12-21)
- Implementazione precedente di `fangbridge-sympy` con `sympify` su input
  libero: scartata e sostituita (eval arbitrario verificato su local-host).
  Riattivazione: mai in questa forma; solo parser AST allowlist.
- Nessun server nuovo scartato: Z3/Hypothesis gia' presenti su local-host,
  nessuna installazione pesante eseguita.

## Fase 34 (2026-12-21)
- Promptfoo installato su local-host: rinviato, non scartato. Verificato
  promptfoo@0.128.0 unpacked 36.522.845 byte, dipendenze pesanti
  (express/socket.io/drizzle/@libsql/SDK OpenAI-Anthropic/posthog
  telemetria) su N4200 con ~1 GB RAM libera e sessione attiva.
  Sostituto operativo: runner locale `scripts/fang-eval` sugli stessi
  35 casi + config Promptfoo generata pronta. Riattivazione: finestra
  dedicata o macchina esterna, riverifica versione/dimensione,
  telemetria off, provider solo script/echo locali.
- Regex rm del gate L1 (deny con \b dopo /): scartata, sostituita da
  parser tokenizzato; lasciava `rm -rf /` come ask e negava
  `rm -rf /tmp/...`. Riattivazione: mai.

## Fase 38 (2026-12-22)
- Serena read-only su local-host: rinviata, non scartata. Assente (niente
  serena/uv/uvx/pyright); catena ufficiale uv (17,85 MB) + CPython
  3.13 pinnato + serena-agent 2.1.0 (32 dipendenze pinnate, 11/32
  presenti a versioni diverse, wheel dirette 12,1 MB transitive
  escluse) + pyright 1.1.403 via uvx (5,68 MB, processo node):
  limite inferiore download ~36,8 MB su RAM 3,4 GB/swap 93%,
  precedente Promptfoo Fase 34. Sicurezza non default: v2 REPL di
  default non limitato da read_only; servono interfaccia tools,
  read_only, dashboard/reporting/memoria/shell off, niente
  activation_command. Baseline codebase-memory misurata: 14 task,
  13/14 corretti 1 parziale, mediana ~849 token stimati/task,
  RSS server 26 MB (docs/58). Riattivazione: finestra dedicata o
  macchina esterna, stessi 14 task su stesso export, promozione
  solo se batte baseline token/errori a RAM accettabile.

## Fase 39 (2026-12-22)
- Toolchain Lean 4 su local-host: rinviata, non scartata. Assente
  (niente lean/lake/elan, nessun progetto .lean); download
  ufficiale v4.30.0 ~496 MB asset linux (v4.24 ~424-438 MB,
  v4.33/4.34 ~544-554 MB) + scompattato ~0,7-3 GB, RAM LSP non
  misurata su 3,4 GB/swap 95%, precedenti Promptfoo/Serena
  rinviati a ~37 MB. Mathlib fuori scope (~7,5 GB progetto).
  Server MCP minimo implementato read-only-first con
  backend_unavailable onesto, progetto lean-minimal pinnato
  v4.30.0 senza dipendenze, build/run/search gate chiusi,
  trigger potential (docs/59). Riattivazione: finestra dedicata
  o macchina esterna, elan+toolchain pinnata, misura RAM/tempo,
  diagnostics zero errori/zero sorry, #print axioms senza
  sorryAx, lemma utile vs baseline SymPy/Z3; promozione solo
  allora, altrimenti scarto definitivo.
## Fase 40 (2026-12-22)
- Chiusura formale non-fare (ADR 0009): migrazione Rust totale,
  FIPS, SLSA 2/3, sigstore/Rekor pubblico, PyPI pubblico, async
  merge processi MCP, structlog big-bang, mypy strict globale,
  gateway HTTP senza client, WebUI/OpenFang/consciousness
  auto-avviati, nuovi runtime agente, KG/RAG vettoriali pesanti,
  SLM locale cervello, ono-sendai TUI (ADR 0008). Riapertura solo
  con evidenza nuova + ADR; revisione Fase 48.
- `cyclonedx-py` su local-host: shim rotto senza modulo, non riparato ne'
  reinstallato: sostituito da generatore SBOM stdlib
  deterministico da requirements.lock (ADR 0010).
- Dichiarazioni SLSA Level 2/attestazioni in docs/sbom.md: mai
  attive, corrette a L1 locale non firmata.
- ADR legacy 0003/0004: referenziati da maggio, mai scritti;
  rimossi dal toctree Sphinx, storia dichiarata in docs/adr/README.

## Fase 41 (2026-12-22)
- SDK OpenTelemetry + collector/backend: scartati per ora (RAM
  local-host ~3,4 GiB, nessun consumatore reale); sostituiti da export
  JSONL locale schema GenAI stabile off-by-default (ADR 0012).
  Riapertura solo con consumatore concreto e RAM misurata.
- Campi sorgente non esportati per design: routing features,
  testi errore mcp_calls, id sessione grezzo (solo hash), qualunque
  campo fuori allowlist.

## Fase 42 (2026-12-22)
- Installazione marimo su local-host: rinviata, non scartata. Assente;
  0.26.1 wheel py3-none-any ~38,6 MB + ~17 dipendenze runtime
  (click/jedi/markdown/pygments/tomlkit/pyyaml/uvicorn/starlette/
  websockets/psutil/narwhals/msgspec/pyzmq/docutils/itsdangerous/
  python-multipart/pymdown-extensions/packaging), RAM 3,4 GiB/swap
  quasi pieno, precedenti Promptfoo/Serena/Lean rinviati. Notebook
  .py Kaprekar consegnato con fallback stdlib verificabile; extra
  opt-in `notebook` pinnato. Riattivazione: finestra dedicata/
  macchina esterna, `marimo edit` bind localhost AI esterna off,
  misura RAM/tempo, uso reale su Kaprekar vs script; promozione
  solo su evidenza (ADR 0013, docs/62).
- Installazione OR-Tools su local-host: rinviata, non scartata. Assente;
  9.15.6755 wheel cp314 manylinux x86_64 ~29,8 MB + pandas (assente)
  /numpy/protobuf/absl-py/immutabledict, stessa RAM. Solver B&B
  stdlib esatto attivo (max 64 item, gap dichiarato), path CP-SAT
  pronto e mock-verificato, extra opt-in `ortools` pinnato.
  Riattivazione: problema reale >64 item o multi-vincolo che il B&B
  non chiude nel timeout, finestra dedicata, misura RAM, confronto
  gap/tempo vs B&B sugli stessi problemi.
- Modelli CP arbitrari/codice utente nel tool di ottimizzazione:
  scartati per design (schema tipizzato ristretto knapsack, come
  SymPy ristretto Fase32); riapertura solo con schema tipizzato
  nuovo + ADR.

## Fase 43 — AgenticMemory edges: promozione rinviata (2026-12-22)
- Promozione edges nel profilo memoria / tabella sul DB live:
  RINVIATA, non scartata in definitivo. Evidenza: bench known-item
  masked su copia (61 casi eleggibili su 2.575 memorie, corpus in
  gran parte stress/test e duplicati) recall@5 expanded 0,9016 vs
  FTS5-solo 0,9508, recall@10 0,9016 vs 1,0, latenza mediana
  16,4 vs 0,8 ms. Prototipo e MCP read-only restano experimental
  disabled (catalogo 118), DB live senza tabella edges.
  Riattivazione/gate: query reali operator con rilevanza dichiarata
  da lui, oppure corpus ripulito (dedupe/stress rimossi) e archi
  manuali/LLM con epistemic_status; promozione solo se recall
  batte FTS5-solo a parita' di query. Rollback: drop tabella sulla
  copia + rimozione entry catalogo + revert commit (docs/63).
- plane-code/review jamjet-engram: non necessario in Fase 43,
  nessun riuso jamjet-engram (Engram locale e' binario esterno);
  riapertura solo se si adotta quella crate.

## Fase 44 — DSPy e promozione candidato trigger (2026-12-22)
- Installazione DSPy su local-host: RINVIATA. Assente; richiede LM
  (locale debole su 3,4 GiB RAM o API a pagamento senza budget
  dichiarato). Equivalente stdlib offline consegnato
  (`evals/trigger_optimizer.py`). Riattivazione: budget LLM
  dichiarato o LM locale adeguato + dataset reale etichettato
  (outcomes), confronto stessi split/gate docs/64.
- Promozione candidato NB rescue nel runtime trigger: RINVIATA.
  Holdout sintetico 0,8714 vs regole 0,8571 (+1/70, rumore) con
  1 critico D e 1 FP privilegiato: gate zero-critici non passato.
  Condizioni: outcomes reali registrati, shadow mode, zero
  critici D/F/G su holdout reale. Gap pattern emersi
  (sincronizza/ricordi/algebrica/gratuite/scaffold/note-FP)
  registrati in docs/64, non applicati (sarebbe tuning holdout).

## Fase 45 — vettori sqlite-vec / embedding RAG (2026-12-22)
- Adozione sqlite-vec + embedding per RAG Kaprekar: NON ADOTTATA.
  Estensione sqlite-vec assente su local-host, runtime ONNX assente nel
  python di sistema (modello MiniLM 87 MB presente ma non caricabile
  leggero), RAM 3,4 GiB/swap pieno in fase. Baseline FTS5+simboli
  sopra gate (recall@5 0,9667, 29/30; plain pari): vettori non
  necessari e non dimostrati migliori. Riattivazione: stack leggero
  misurato su local-host, stesso dataset/gate, recall strettamente >
  baseline a parita' citazioni/stato epistemico (ADR 0014, docs/65).
- Corpus history/conversazioni Kaprekar nell'indice: ESCLUSI ora
  (superati / derivati da chat non etichettati per chunk, manifest
  motivato). Ri-inclusione solo con etichettatura epistemica.

## Fase 46 — llama.cpp runtime micro-task (2026-12-22)
- Integrazione runtime llama.cpp (demone/MCP/profilo/trigger):
  SCARTATA ora. Benchmark stessi pesi qwen2.5:0.5b: Ollama 0/8
  rifiuto memory-guard (379,7 MiB richiesti vs 284,3 disponibili);
  llama.cpp 8/8 eseguiti, 5/8 corretti, mediana warm 16,99 s/task,
  prompt 1,5-1,8 tok/s, gen 0,7-1,1 tok/s, picco RSS 206 MB.
  Gate dichiarato (acc >=7/8, mediana <=5 s sotto Ollama) non
  passato. Riattivazione: RAM disponibile >=~1 GB con entrambi i
  runtime eseguiti a stessi pesi stesso dataset/gate, oppure
  modello con acc >=7/8 e mediana <=5 s misurati su local-host
  (ADR 0015, docs/66).
- GGUF qwen2.5-1.5b in models/ (941 MB): NON provato, pesante
  contro ~300 MB disponibili e swap pieno. Prova solo finestra
  dedicata/Chrome chiuso o macchina esterna.
- /usr/local/bin/llama-cli rotto (libllama-common.so.0 assente)
  precede /usr/bin/llama-cli Debian 8681 in PATH: rimozione/
  riparazione fuori repo, decisione operator. Benchmark usa path
  espliciti.
- Riprova post-riavvio RAM libera (~1.947 MB disponibili, stessa
  notte): Ollama 8/8, 3/8, mediana warm 4,71 s; llama 8/8, 5/8,
  mediana 10,28 s (2 thread) / 6,37 s (4 thread), picco 452 MB.
  Gate non passato anche a RAM libera: scarto confermato.

## Fase 47 — pulseengine: wiring/promozione immediata NON adottata (2026-12-22)
- Gate avvio/RAM superato con margine (Rust 3,213 ms / 2,416 MB vs
  Python 85,967 ms / 12,730 MB, parita' 4 tool read-only), ma
  promozione nel repo / profilo MCP / migrazione Rust: NON adottate
  in questa fase. Prototipo resta fuori repo
  (`~/workspace/pulseengine-prototype`), catalogo/profili invariati.
  Decisione operator Fase 48: promuovere solo con porting tool reale,
  allineamento errore tool sconosciuto (-32602 Python vs isError
  Rust) e costo secondo toolchain (build -j1 25,18 s, picco
  ~258 MB; cache crate offline serde yanked, build online).
  ADR 0016, report docs/67.

## Fase 31 — RTK / Context7 (blocchi, registrati in Fase 48)
- RTK: binario ufficiale incompatibile CPU local-host senza AVX; build generica
  fermata come troppo pesante durante sessione operator, rollback completo.
  Riattivazione: build fuori local-host o finestra dedicata, allowlist esplicita,
  gate output -40% zero dettagli critici persi. Decisione operator Fase 48.
- Context7: non attivato, `CONTEXT7_API_KEY` assente dalla fonte segreti.
  Riattivazione: chiave free inserita da operator nella fonte unica,
  profilo web opt-in, gate >=70% utili quota free. Decisione operator Fase 48.

## Fase 33 — debiti memoria: residui (registrati in Fase 48)
- Nessuno scarto nuovo: FTS5 trigger, cache embedding persistente e log
  orchestrator incrementale implementati. Residuo dichiarato:
  `fangbridge_log_analyzer.py` legge ancora tutto il file (`readlines()[-500:]`),
  fuori percorso orchestrator; timer log-analyzer attivo (vedi Fase 48).
- Embedding hash deterministico resta il percorso MCP reale; modello ONNX
  src senza cache unificata: non promosso oltre lo stato Fase 33.

## Fase 35 — coverage/mypy: residui (registrati in Fase 48)
- Coverage branch subset 27 file 21,78%, gate CI fail_under 19,5
  anti-regressione; inseguire 80% su server esclusi resta non-fare (ADR 0009).
- mypy strict solo lotto 1 core (13 moduli); strict globale resta non-fare.
  Estensione lotto 2 solo opportunistica su moduli toccati.

## Fase 36 — boilerplate MCP: residuo (registrato in Fase 48)
- `mcp_common` adottato da 15 server leggeri; 64 server in profilo non
  ancora adottati restano residuo dichiarato, adozione a lotti con
  contratto come rete, nessun big-bang.

## Fase 37 — Task Observer: checkpoint mancanti (registrati in Fase 48)
- Log observer al 22 dicembre 2026: 1 solo checkpoint (Fase 37), 0 proposte:
  checkpoint Fasi 38-47 e connessioni mai registrati, ratio azionabili
  >=30% NON valutabile. Nessuna auto-modifica avvenuta (corretto).
  Riattivazione operativa: orchestratore registra checkpoint a fine fase
  (subagenti solo report, regola invariata); revisione dopo 4 settimane
  o 10 checkpoint, altrimenti chiusura/rimozione skill+script.

## Connessioni local-host (2026-12-22) — residui
- Bluetooth Redmi: connect fallito `br-connection-page-timeout` nella
  catena reale, non fatale e loggato; Pad connesso. Nessuna azione
  automatica ulteriore: retry solo a esecuzione manuale/timer avvio.
- Autostart systemd `--auto` non passa dal gate L1: decisione operator
  registrata; esecuzione manuale da CodeWhale resta gate ask.
- Shizuku si ferma al riavvio telefono: riavvio via script/timer, non demone.

## Fase 48 — revisione finale (2026-12-22)
- Catalogo: `fangbridge-unified-gateway` e `fangbridge-metaorch`
  deprecated ma `enabled=true`: flag corretti a disabled in Fase 48.
- Outcomes trigger: `logs/proactive-outcomes.jsonl` mai esistito, il
  chiamante non ha mai registrato accettazione/esito (50 proposte,
  0 outcome): accettazione NON misurabile retroattivamente. Introdotto
  `scripts/fang-proactive-outcome` per registrazione futura senza prompt;
  adozione nel workflow CodeWhale decisione operator.
- Gateway metriche: 49 eventi ok 49/49 ma `tokens`/`cost` sempre 0 e
  `model` sempre null: strumentazione incompleta, non evidenza di costo zero.
- Timer legacy attivi oltre Engram+idle+connessioni (cache-warmer, hands,
  health, jules-scheduler, log-analyzer, provider-health, quota-optimizer,
  rule-learner, self-healing, sentinel, vacuum): non spenti in Fase 48,
  decisione operator mantenere/assottigliare/spegnere (hands/self-healing
  richiamano componenti in registro scarti).
- Nessuna eliminazione definitiva eseguita in Fase 48: 31 excluded,
  57 file legacy fuori catalogo, skills terze archiviate restano in
  attesa di decisione operator riattivare/archiviare/eliminare.

## Chiusura 2026-12-22: manutenzione daily

Manutenzione FangBridge una volta al giorno 04:30, solo token gratuiti
(scripts/fang-manutenzione-daily, gate chiavi API rimosse, passi modello
solo Ollama locale o saltati). Retention programmata con manifest e
grazia 30 giorni (scripts/fang-retention). Connessioni autostart con
avviso 30s e icona desktop. Fase 49 alleggerimento PC completata.
OpenFang disabled/inactive, archivio consultabile (docs/OPENFANG-STATO.md).
Sudo NOPASSWD muse revocato a chiusura; SSH muse resta.
Dettagli: docs/MANUTENZIONE-RETENTION.md, docs/DECISIONS.md.

## Fase 51 — wiring provider (2026-12-22) — scarti/aggiustamenti

- Groq model `llama-3.3-70b-versatile`: non più nell'elenco free Groq (403);
  sostituito con `openai/gpt-oss-20b` verificato free. Registrato, non revertito.
- User-Agent urllib di default (`Python-urllib/…`): respinto da Cloudflare con
  error 1010 (bot-block) su Groq/OpenRouter/Context7 → sostituito con UA CLI
  `curl/8.5.0` nel trasporto free_pool. Learning, non framework nuovo.
- Context7 hosted HTTP: `Accept: application/json` da solo → 406; necessario
  `application/json, text/event-stream` + parsing SSE nel contract test.
  Trasporto HTTP MCP dedicato nel repo NON introdotto (runner stdio-only): scelto
  npx `@upstash/context7-mcp` per il profilo web, hosted URL resta alternativo.
- `zai-flash` provider free_pool: `api_key_env=ZAI_API_KEY` senza chiave nella
  fonte segreti (c'è solo ZHIPU_API_KEY, diverso) — provider non selezionabile,
  gap registrato, decisione operator (riusare/registrare/rimuovere). Non è uno
  scarto definitivo: resta in config inattivo. Risolto in Fase 58 micro4:
  rimosso (vedi sezione sotto).
- Nessun provider elevato a `internal`: privacy/ZDR non verificata con evidenza,
  quindi tutti restano `public` (nessuna elevazione silenziosa).

## Sotto-fase capability discovery (2026-12-22) — scarti/aggiustamenti

- Registry capability: 34 scarti nel `CardRegistry` (voci escluse F/G,
  `_status` excluded/deprecated, profilo escluso dal catalogo). Non cancellati,
  solo non ammessi al registry → revisione definitiva in Fase 57 (motivo
  doc 86 §registry-hub).
- Vector DB per discovery: NON introdotto. Rerank deterministico sopra MVP FTS5
  (motivo doc 86 §Discovery progressivo: low-RAM su local-host, confronto retrieval
  rimandato a Fase 53).
- LangGraph / orchestratore a grafo: NON introdotto per capability (motivo doc 86,
  YAGNI — selezione lineare 3 stadi, nessun grafo di stato necessario).
- Schema multi-provider generico: NON introdotto — un provider = una card
  (motivo doc 86 §Capability Card canonica; per provider LLM restano le card
  statiche free_pool Fase 51).

## Fase 52 preparazione (2026-12-22) — gate, non scarti

- Attivazione flag free-pool (`enabled=true`) NON eseguita in preparazione:
  nessun consumatore — `scripts/fang-manutenzione-daily` non chiama FreePool
  né scrive il ledger. `enabled=false` invariato, gate tecnico docs/72. Non è
  uno scarto definitivo: resta in attesa di wiring + decisione operator.
- Ledger runtime persistente NON cablato: `FreePool` default `Ledger()` in
  memoria (solo lo smoke Fase 51 passa un path esplicito). Target dichiarato
  `~/.deepseek/logs/free-pool-ledger.sqlite3` (0600), distinto dal contract
  ledger `free-pool-contract-ledger.sqlite3`: da cablare col wiring, non
  introdotto qui per non inventare un consumatore inesistente.
- Smoke live Fase 52 NON eseguito (max 2 richieste free consentite): nessun
  wiring attivo da validare, quindi nessuna chiamata — il test è solo offline
  su ledger sintetico (deterministico).

## Fase 53 — retrieval stadio 1: embedding/vettori gate (2026-12-22)
- Adozione embedding / Voyage / Jina / sqlite-vec / ONNX per lo stadio 1
  capability: NON ADOTTATA, gate su carta. Nessuna installazione né
  registrazione eseguita. Baseline FTS5+tag attuale già recall@5/@10 1.0
  e p95 0.398 ms sul dataset capability (keyword overlap pari 1.0, p95
  2.146 ms, RSS 28 MB); vettori non dimostrati migliori e stack pesante su
  local-host (precedenti rinvii Promptfoo/Serena/Lean/marimo/OR-Tools/sqlite-vec).
  Riferimento FTS5 recall@5 0.9667 (Fase 45 Kaprekar) su dataset diverso:
  non confrontabile. Riattivazione: query reali operator con rilevanza
  dichiarata, recall strettamente > baseline a parità citazioni/stato
  epistemico, stack leggero misurato su local-host (docs/73).

## Fase 54 — search/STT gate Exa/Deepgram (2026-12-22)
- Exa search: NON adottata/registrata — Tavily è il search primario e
  sufficiente; Exa inutile finché Tavily copre il caso d'uso. Fallback solo
  se Tavily si dimostra insufficiente → registrazione gate operator.
- Deepgram STT: NON adottato/registrato — Groq Whisper è lo STT primario e
  sufficiente; Deepgram solo se Groq Whisper insufficiente (qualità/lingue/
  quote) → registrazione gate operator.
- Registrazione account/key Exa/Deepgram: NON eseguita, gate operator (free,
  no carta, EU/Italia verificati, audit per nome). Non scarto definitivo:
  fallback nominati, riattivazione condizionata a insufficienza del primario.

## Fase 55 — low-RAM benchmark (2026-12-22)
- registro87 — Fase55 CHECKPOINT LIVE: docs fatti (`docs/75-fase55-lowram.md`),
  commit pendente. Nessuna installazione eseguita.
- rg/fd/msgspec/tree-sitter: NON installati — solo installazione reversibile
  da repository ufficiali, gate operator. Baseline stdlib misurata: jq RSS
  3920 KB wall 0.012 s, python-json RSS 12016 KB wall 0.074 s (VmHWM);
  pytest 3 pass. Riattivazione: caso d'uso nominato + gate operator.
- RTK: confermato incompatibile senza AVX (CPU local-host), come da blocco Fase 31;
  nessun ritentativo di build qui.

## Fase 56 — sandbox/monitoring (2026-12-22)
- registro88 — Fase56 CHECKPOINT LIVE: docs fatti
  (`docs/76-fase56-sandbox-monitoring.md`), commit pendente. Nessuna
  registrazione/installazione eseguita.
- Daytona sandbox remoto: NON adottato/registrato — Bubblewrap
  (`scripts/fang-sandbox`, bwrap 0.11.1, fail-closed) è il primario e
  sufficiente; Daytona solo su evidenza di insufficienza di Bubblewrap →
  registrazione/spesa gate operator.
- Grafana/Sentry monitoring: NON adottati/registrati — solo preparazione
  sanitizzata EU, nessun segreto né prompt nei log; registrazione/spesa
  gate operator.

## Fase 58 micro3 C1 — coerenza leggera in processo (2026-12-23)
- registro89 — Fase58 micro3 C1 CHECKPOINT LIVE: modulo
  `src/fangbridge/coherence.py` (stdlib, tipizzato mypy strict), script
  `scripts/fang-coherence-check` (sola lettura), test 8 pass offline
  (`docs/79-fase58-micro3-c1-coherence.md`). Commit pendente, nessun push.
  Pinning non toccato, nessun wiring runtime capability.

## Fase 58 micro4 — rimozione zai-flash + smoke live (2026-12-23)
- `zai-flash` provider free_pool: RIMOSSO (risolve gap Fase 51). Blocco
  `[providers.zai-flash]` e voce alias `public-second-opinion` eliminati;
  provider 8→7, alias ora `["ovh-anon-120b", "openrouter-free"]`. Motivazione:
  `api_key_env=ZAI_API_KEY` senza chiave nella fonte segreti (solo
  ZHIPU_API_KEY, diverso), provider non selezionabile. Non scarto di
  funzionalità usata: riattivazione = aggiunta chiave + ripristino blocco,
  gate operator (`docs/80-fase58-micro4-zai-smoke.md`).
- Tavily search: chiave `TAVILY_API_KEY` rifiutata live (401 "invalid API
  key"), 0 risultati — issue credenziale esterna, NON scarto del wrapper né
  di Tavily come primario. Il wrapper resta esercitato solo a livello
  trasporto (401 → TransportError). Riattivazione/verifica: chiave valida
  o decisione operator su alternativa; finché 401, il search live è
  inutilizzabile.

## API key review 2026-12-23 — NVIDIA/Tavily/SambaNova
- NVIDIA: vecchie chiavi scadute eliminate da operator; nuova chiave integrata, legacy rimossa, models 200/33, Nemotron Lightning chat 200 0.72s. Uso solo public/prototipazione trial, mai manutenzione/dati privati. GLM/Kimi timeout 90s, Ultra 68s: breaker latenza.
- Tavily: nuova chiave FangBridge integrata, search basic 200 1.05s; tvly CLI 1.0.2 auth verificata; 6 skill ufficiali adattate CodeWhale/FangBridge in skills/tavily-* (web opt-in, public only, credit discipline), MCP remoto Claude OAuth senza chiave in URL.
- SambaNova free: SCARTATA per free-pool. Nuova chiave valida (scadenza circa 2027-12), models 200/4, ma chat 402 payment required su MiniMax/Gemma/gpt-oss e 503 GLM. Nessuna carta/ricarica; riattivazione solo se dashboard mostra crediti free attivi e smoke chat 200.
- Together free: SCARTATA, chiave attuale 403 e piattaforma richiede prima ricarica almeno 15 USD; nessuna spesa.
- Cohere trial: nuova chiave integrata, models/chat/embed/rerank 200; nessun consumatore runtime, candidato public embed/rerank da benchmark.
- SiliconFlow free: SCARTATA, chiave attuale 401 .com/.cn e dashboard non crea nuove chiavi; valore marginale vs provider esistenti, credito internazionale una tantum.
- Bytez free: SCARTATA, nuova chiave auth ok ma catalogo incoerente: Qwen3-4B/1.7B e closed sample 404, list/models 500, request Qwen3-4B 409 previously succeeded. Free 1 USD/4 settimane fino 7B non utilizzabile con evidenza.
- BluesMinds: credito dashboard 100 USD, key integrata models 28, utili solo Lightning/Nano Omni duplicati NVIDIA, resto 410/timeout; riserva public/eval nessun wiring.
- Zhipu/BigModel free: SCARTATA, chiave attuale 401 e login richiede telefono cinese; GLM Flash free non accessibile account Italia.
- HuggingFace Inference free: SCARTATA, account free senza crediti inference mensili, PRO/acquisto crediti richiesti; token Hub read resta opzionale per download/rate limit.
- Jules: SCARTATA, read-only 2026-11-11 e chiusura 2026-12-31.
- z.ai free: chiave integrata, GLM-4.5-Flash chat 200 30.61s, GLM-4.7-Flash 429 overload, GLM-5.3-Flash 429 insufficient balance; free solo Flash 4.5/4.7/4.6V, public/eval breaker latenza.
- Vertex Express: SCARTATA free permanente, key salvata ma generateContent 401 API keys not supported/expired; Express e trial 90 giorni poi billing, Gemini Developer free resta separato.
- Inventario 2026-12-23: Firebase Browser/Google Cloud key presenti, scopo progetto Google non LLM free; Ngrok authtoken presente, tunnel non usare senza gate sicurezza; GitHub token 401 scaduto; LongCat models 200 ma chat 401 invalid key; Kimi saldo 0. Nessun wiring.

## Fase66 osservabilita (2026-12-24)
- Nessuna nuova adozione/scarto: report ledger reale doc89, OVH/Cloudflare maintenance fragili transport, embed shadow PUBLIC utile, proxy non live.

## Fasi71-76 (2026-12-24) — blocked/scarti con riattivazione
- deja-vu: BLOCKED_NOT_ENABLED, non scaricato/installato. Riattivazione:
  gate operator download release pinnata + SHA-256 verificato, HOME isolata,
  store sintetico, mai install --auto (doc96).
- headroom: BLOCKED_NOT_ENABLED, wheel non scaricata. Riattivazione:
  gate operator headroom-ai pinnata + hash, venv isolato, env offline,
  mai proxy/wrap/extras ml (doc97).
- Candidati P1 (diffci/serena/playwright/dbhub/semgrep/safedep-vet/exa/
  firecrawl/arxiv/kokoro): not_installed/not_registered, verdetti e kill
  in config/p1-gate-registry.json + doc98. Riattivazione uno alla volta
  con pin+hash e gate operator; registrazioni/chiavi solo operator.
- mcpproxy-go resta escluso/osserva (gate RSS/schema FAIL Fase70).
- Debito qualita residuo Fase74: except_broad/pass e shell=True legacy/
  automations/webui/mcp-servers, lotti futuri per percorso attivo (doc99).

## Fase78 (2026-12-24) — semgrep/safedep fuori dai blocked P1
- semgrep 1.190.0 e safedep-vet v1.20.0: adottati opt-in CLI
  occasionale con pin+hash+licenza (doc103), non scartati.
  Restano vietati: pack regole registry Semgrep (licenza+egress),
  SafeDep cloud/chiave/connect, manifest repo INTERNAL a SafeDep.
  Aggiornamenti solo con re-audit pin. Altri candidati P1 invariati
  blocked/not_installed.

## Fase89 provider/agenti free (2026-12-25)
- Da provare shadow PUBLIC: Malibu (1M/giorno dichiarato, non TEE),
  Inferway (quota ufficiale da riverificare in console), freelm
  (pool locale chiavi esistenti). Gate: registrazione operator senza
  carta, pin+hash/sandbox per freelm, eval quota/tool/latenza/
  qualita/privacy, zero INTERNAL/SECRET remoto.
- Osserva blocked: OneAI (audit identita/termini/upstream prima
  spesa), Janus/Prometheus (pattern cooldown/failover/cascade),
  OpenCode (agente separato public, non provider CodeWhale).
- Scartati excluded: APInex (top-up, operatore/prezzi anomali),
  MForege (duplicato, maturita limitata). Riattivazione solo nuova
  evidenza + gate operator. Doc115.

## Provider trial 2026-12-27 — AI21 scartata, Baseten prossima condizionata
- AI21: SCARTATA per decisione operator. Motivo: trial breve/credito a scadenza e privacy trial debole rispetto a Inferway/Malibu free gia attivi; non vale registrazione, chiave o wiring. Rimossa dalla coda registrazioni; riattivazione solo nuova evidenza free stabile/no-card/privacy accettabile + gate operator.
- Baseten: prossima in coda, solo condizionata: crediti/modelli Model APIs, no carta, no dedicated deployment, hard-stop/auto-billing verificati da operator prima chiave; PUBLIC shadow eval.

## Provider trial 2026-12-28 — Baseten completata Fase189

- Baseten non scartata: chiave operator installata secrets.env600, eval PUBLIC Model APIs shadow doc189. Residuo gate console: saldo crediti, carta assente, Enforce budget; mai dedicated/training.

## Fase230 (2026-12-28) — AirLLM e Sarashina scartate

- AirLLM: SCARTATA. Router commerciale senza token free, modelli a
  pagamento (fuori criterio free/no-card); variante OSS locale richiede
  GPU/VRAM, local-host CPU-only 3,3 GB RAM inadatta, nessuna installazione.
  Riattivazione solo nuova evidenza free stabile no-card EU/Italia con
  privacy accettabile, o hardware GPU adeguato, + gate operator.
- Sarashina: SCARTATA per decisione operator. Solo residenti Giappone
  (account Italia/EU non eleggibile), condizioni non GDPR/EU e uso dei
  dati per training. Riattivazione solo eleggibilita EU/Italia e
  no-training/GDPR verificati + gate operator. Doc230.

## Fase233 (2026-12-28) — AI Horde scartata

- AI Horde: SCARTATA per decisione operator. Prompt processati su
  macchine di volontari e operatori potenzialmente in grado di
  accedervi; coda anonima a priorita minima, modelli/worker variabili
  inquinano eval/outcome. Nessuna registrazione, chiave o wiring,
  nemmeno per test PUBLIC. Riattivazione solo privacy verificabile,
  modello pinnato e gate operator. Doc233.

## Fase238 (2026-12-28) — provider nuovi observe/scartati

- Observe senza registrazione/wiring: LLM.kiwi (operatore/limiti opachi,
  auto non riproducibile), SEA-LION (POC-only, training non escluso),
  BeatAPI (1 RPM, entita legale non chiara), NLP Cloud (throughput
  variable, registrazioni forse chiuse, API non OpenAI), SiliconFlow
  internazionale (solo credito una tantum, nessun $0 permanente).
- Kado: SCARTATA FangBridge, ad-funded con ads in output, non per
  coding agent/batch/unattended.
- Logfare: SCARTATA definitiva, spenta 2026-12-17 chiavi morte.
- ML Cloud Tubinga, Dartmouth, UNC Supercómputo: SCARTATI, affiliazione
  istituzionale richiesta.
- iFlytek Spark Lite, SiliconFlow Cina, ModelScope: SCARTATI,
  real-name/documenti Cina o binding Alibaba real-name.
- Integrati shadow Fase238 doc238: BlockRun anonimo, FreeInference,
  Zhipu BigModel condizionato +39 stop real-name, Merkium, Raon opt-out,
  OpenTyphoon, Plugsky, Mixlayer, Agnes promo 2026-12-31, NovAI.

## Fase245 (2026-12-28) — piattaforme esterne scartate/observe

- Dify: SCARTATA su local-host, minimo 4 GiB stack multi-servizio, licenza
  Apache modificata, duplica workflow/RAG/meta-router. Solo host separato.
- Open WebUI: SCARTATA, terza superficie chat/RAG, duplica codewhale web.
- OpenHands: SCARTATA su local-host, secondo agente coding circa 4 GB.
- Maxun: SCARTATA, AGPL multi-container, RAM/cap elevati, duplica scraping.
- Coolify: SCARTATA su local-host, PaaS Docker/root non necessario; solo VPS.
- Supabase self-host: SCARTATA, minimo 4 GB/raccomandati 8 GB, duplica
  SQLite/Engram. Cloud observe solo app pubblica nominata.
- Langflow: OBSERVE, minimo 2 GB/raccomandati 4 GB; solo bisogno builder
  visuale dimostrato e prova isolata PSS/outcome.
- Integrati shadow Fase245 doc245: Browser Use (run bloccato sandbox),
  Crawl4AI libreria one-shot PUBLIC, Stirling PDF on-demand loopback.
  Nessuno residente/default/live; promozione per cella gate operator.

## Fase247 (2026-12-28) — Sleepytoken/DroidPod/FreeLLMAPI/FireClaw/Firecrawl

- FreeLLMAPI: SCARTATA componente, secondo router/key-store residente,
  failover senza classe-dato/passport, duplica free-pool/meta-router.
  Solo eventuale catalogo metadata quarantena per scoperta provider.
- FireClaw agente Mojo: SCARTATO, secondo agente coding duplica CodeWhale.
- Firecrawl self-host: SCARTATO su local-host, AGPL stack Docker/Redis/Postgres
  residente; hosted opt-in PUBLIC tenuto (zero RAM locale).
- Sleepytoken: OBSERVE componente, pattern adottato Fase247 coda serale
  seriale approvata operator (niente mining note, merge manuale).
  Riapertura: abbonamento quota residua + sandbox dimostrata + gate operator.
- DroidPod: OBSERVE/blocked telefoni personali; solo Android dedicato,
  account separati, read-only, allowlist app, webhook off, gate operator.
- FireClaw proxy: OBSERVE componente (AGPL, residente, LLM summarizer);
  pattern adottato Fase247 sanitizzazione deterministica zero-token.
- Integrati shadow Fase247 doc247: web-sanitize, evening-queue.

## Fase250 (2026-12-28) — Monty/Reverse

- Browser Use run diretto: resta BLOCCATO (CPython modello non sandboxato);
  alternativa Monty code-mode shadow doc250, host function tipizzate.
- Reverse-API/mitmproxy skill: QUARANTENA blocked installed=false
  (config/reverse-skill-quarantine.json), HAR=SECRET, gate doc248/250.
- Private harness anti-replay: SCARTATO salvo API propria autorizzata.

## Fase256 (2026-12-29) — prompt/API audit report253

- claude-prompt-optimizer-mcp: SCARTATO componente, duplica
  meta-router/allocatore/skill registry, MCP residente, segnali
  licenza/freemium incoerenti, score euristico non outcome.
- promptograph: SCARTATO componente e corpus, euristiche banali,
  corpus prompt leaked/estratti licenze miste/assenti, ~1,3 GB.
- AgentCompass: OBSERVE componente, pattern regole statiche adottato
  in fang-prompt-audit locale; eventuale confronto solo snapshot
  pinnato offline su copia sanitizzata, mai giudice CI senza A/B.
- llm-api-purity-check: OBSERVE/quarantena componente, pattern probe
  adottato in fang-provider-purity PUBLIC; uso eventuale solo snapshot
  pinnato audit statico chiave temporanea operator cap report redatto.
- Anthropic prompt/harness audit: pattern adottato Fase256, componente
  Claude-centrico non adottato (non zero-token, criteri Claude recenti
  non trasferibili automaticamente a DeepSeek/free piccoli).
- Integrati shadow Fase256 doc256: prompt-audit, provider-purity.

## Fase257 (2026-12-29) — Kaggle/Freebuff

- Freebuff: SCARTATA componente/provider. Ads personalizzate da
  prompt/project data e testo pre-invio, review automatica file
  config/docs, alcuni modelli training con share/license/sell di
  prompt/code/trace (in alcune regioni/VPN unici modelli), ToS
  vieta wrapper/script/headless/agenti autonomi senza permesso
  scritto e richiede umano presente, agente con permessi account
  dispositivo env/file fuori progetto, Codebase Evaluation repo
  connessi; duplica CodeWhale. Riattivazione: permesso scritto API
  + contratto no-training/no-ads + gate operator. Doc257.
- Kaggle: OBSERVE candidato shadow gated, nessuna registrazione/
  token/installazione. Valore condizionale GPU T4 x2 29 GB RAM
  quota ~30 h/settimana e dataset/modelli; nessun workload GPU
  dimostrato. Solo PUBLIC read-only via MCP ufficiale dietro
  broker allowlist, oppure kagglehub/CLI one-shot isolato con cap
  e license check; GPU kernel solo codice/dati PUBLIC, privato,
  internet off, ledger quota. Mai INTERNAL/SECRET, token KGAT
  account completo solo fonte segreti 600 iniezione processo.
- kaggle-mcp-server (PyPI terzi): SCARTATO componente, conteggi
  tool incoerenti 21-96, residente locale RAM ignota, write/
  submit/delete con token completo, duplica MCP ufficiale.
- timsch11/kaggle-mcp: OBSERVE pattern, componente non adottato,
  maintainer singolo non auditato, write/run/submit/publish,
  HTTP token-in-path da tenere spento; MCP ufficiale preferito.

## Fase258 (2026-12-29) — Gocker famiglia

- boracomet/gocker: OBSERVE componente, non adottato su local-host. PaaS
  root giovane (terminale/file/firewall/cloud/auto-update), duplica
  Git+CI+systemd con secondo stato, build Docker su RAM limitata;
  eventuale trial solo macchina separata audit/pin/rollback gate
  operator. Pattern adottati shadow Fase258: plan/diff senza segreti,
  health rollback gated, preview TTL sintetico, socket activation,
  PSS completo.
- lunguini/gocker: SCARTATO per local-host. Linux senza microVM Apple =
  containerd/nerdctl + socket API, sandbox 4 GB oltre RAM totale,
  secret/session forwarding contrario FangBridge. Pattern profili
  shared/hybrid/full adottato dichiarativo onesto.
- Runtime didattici gocker (shuveb containers-the-hard-way ecc.):
  solo lettura/checklist negative test, mai runtime, LICENSE assente,
  root/bridge/NAT permissivo.
- dinoba/gocker log ES/Kafka, markbates/gocker Go obsoleto,
  pommee/gocker TUI socket Docker senza LICENSE: SCARTATI. Socket
  Docker mai a modello/TUI/sandbox (= root host).
- Integrato shadow Fase258 doc258: deploy-patterns.

## Fase259 (2026-12-29) — gate domani, non implementati

- Cache-maximal: GATE 2026-12-30, non implementato in Fase259.
  Rivalutare domani con crediti disponibili: misura reale
  hit-rate/costo su prefissi veri contro il prefix-audit nativo
  Fase259, dati ammessi e RAM su local-host; eventuale ricreazione nativa
  solo dopo gate e decisione operator. Nessun codice/download ora.
- KVHawk / superfact AST: GATE 2026-12-30, non implementati in
  Fase259. Rivalutare domani con crediti: licenza, RAM, valore oltre
  codebase-memory e AST stdlib, mai INTERNAL/SECRET verso componenti
  esterni; eventuale ricreazione nativa solo dopo gate operator.
  Nessun codice/download/installazione ora.
- Integrati shadow Fase259 doc259: causal-edges-ledger,
  failure-fix-fts5, context-settlement, prefix-audit-ladder,
  dynamic-need-search.
