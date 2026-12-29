# Coesione globale FangBridge (Fase 26, 2026-12-21)

Indice omnia comprensivo: ogni componente è integrato nelle configurazioni
reali oppure escluso con registrazione. Nessun push senza approvazione operator;
push sempre e solo su repository privato.

## Configurazioni reali (fonte di verità operativa)
- Core MCP: `mcp.json` (7 server) — applicato a CodeWhale.
- Profili opt-in: `mcp-profiles/{core,coding,memoria,web,proattivo,nicchia,telefono,privilegiato,matematica,sperimentale}.json`
  (7/24/7/8/12/14/2/19/3/0 server), applicabili con `fang-mcp-profile`.
- Catalogo: `mcp-catalog.json` 115 voci, flag `_status` active 76 / excluded 31 /
  experimental 5 / deprecated 3, con profilo ed esito test per gli active.
- Segreti: fonte unica `~/.config/fangbridge/secrets.env` (700/600), wrapper
  least-privilege `fang-mcp-run`, audit per nome mai valore (`docs/SECRETS.md`).
- Hook L1 `tool_call_before` + audit JSONL (`docs/matrice-negazione-l0-l4.md`).
- Trigger meta-router `fang_propose` (`docs/TRIGGER-META-ROUTER.md`): A–E
  proposti, D con approvazione, F/G mai proposti.
- Demoni attivi: solo Engram (7437) e idle; altri spenti riattivabili.
- Full mode agenti/sub CodeWhale con gate L1 e rollback documentati (Fase 20).

## Documents e riferimenti
- Classifica 99 server, strategie/rischi/soluzioni: `docs/CLASSIFICA-99-SERVER.md` (+CSV).
- Scarti/esclusioni con motivo e riattivazione: `docs/REGISTRO-SCARTI.md`.
- Architettura: `docs/ARCHITECTURE.md`; decisioni: `docs/DECISIONS.md`;
  integrazione CodeWhale: `docs/INTEGRAZIONE-CODEWHALE.md`;
  confini repo: `docs/CONFINI-REPO.md`; test: `docs/TEST_REGISTRY.md`.
- Report fasi 0–26: `docs/NN-fase*.md` e copia workspace diagnostica.
- Skill subagenti: `skills/fangbridge-subagents/SKILL.md`.

## Qualità (Fase 25–26)
- 297 file Python / 37.828 LOC inventariati; F821 azzerati; docstring moduli
  mcp-servers complete; pulizia ruff sicura a lotti con test contratto/fast suite.
- Debito residuo dichiarato: E701/E501/E702/E722/F401/I001 in mcp-servers,
  mypy src, bandit — lotti successivi, nessun refactor rischioso in blocco.

## Aperti
Push Fasi 18–26 (approvazione operator), rotazione chiavi `.env`/DSHBox,
revoca sudo temporaneo, ExampleISP via intestatario, osservazione gateway/router.

## Fase 33 — debiti memoria (2026-12-21, anticipata da roadmap report 51)
- FTS5 memoria external-content + trigger (`mcp-servers/fang_memory_index.py`,
  DDL speculare in `src/fangbridge/core/db.py`): edit cercabile solo col
  testo nuovo, lettori filtrano `deleted=0`, integrity-check rank=1.
  DB live migrati con backup: memory.db 2.442/2.442, fangbridge.db 2.021/2.021.
- Cache embedding persistente write-through SQLite, chiave hash(modello+testo),
  cap 500 LRU, invalidazione testo/modello, legacy migrate on-hit.
- Log orchestrator/auto-debug incrementali offset/inode
  (`mcp-servers/fang_log_tail.py`, stato in `~/.deepseek/state/`),
  `full=true` per scansione finestra. Report `docs/52-fase33-debiti-memoria.md`.
- Nessun push in questa fase (push a fine Fase 45, repo privato).

## Fase 32 — SymPy ristretto + Z3 + Hypothesis (2026-12-21)
- Profilo opt-in `matematica` (3 server, env vuota): `fangbridge-sympy`
  riscritto ristretto (parser AST allowlist `fang_math_parser`, mai
  sympify libero; Kaprekar esaustivo memoizzato; timeout/memoria;
  epistemic_status) spostato da coding, `fangbridge-z3` nuovo
  (controesempi/vincoli SMT, venv kaprekar1 esistente), epistemic.
- Trigger meta-router matematica (Kaprekar 0,90; simbolico/Z3 0,85),
  gate L1 read esplicito per tool matematici, Hypothesis invarianti in
  `tests/test_fase32_math.py`. Contratto 96/96, fast suite 83/3.
  Report `docs/53-fase32-sympy-z3-hypothesis.md`. Nessun push (Fase 45).

## Fase 34 — Promptfoo eval offline + Bubblewrap sandbox (2026-12-21)
- Eval regressioni `evals/` (35 casi: trigger meta-router, gate L1,
  skill) con runner locale `scripts/fang-eval` e config Promptfoo
  generata (`evals/promptfooconfig.yaml`, provider script locale,
  nessuna chiamata LLM). Promptfoo non installato: pacchetto pesante
  verificato (0.128.0, 36,5 MB unpacked + dipendenze telemetria/SDK),
  blocco registrato in REGISTRO-SCARTI, riattivazione fuori local-host o
  finestra dedicata.
- Sandbox opt-in `scripts/fang-sandbox` (bwrap 0.11.1, fail-closed):
  rete off, home invisibile, env ripulita, workspace rw esplicito,
  bind sensibili rifiutati; MCP sperimentali via --ro codice.
  Gate L1 invariato e non bypassato.
- Fix gate L1 da eval: `rm -rf /`/`~` ora deny (prima ask), varianti
  flag deny, `rm -rf /tmp/...` ask (prima deny falso positivo).
  Test Fase 34 25 passed, eval 35/35, fast suite 83/3.
  Report `docs/54-fase34-promptfoo-bubblewrap.md`. Nessun push (Fase 45).

## Fase 35 — coverage branch + mypy strict lotto 1 (2026-12-22)
- Coverage branch src+hooks rimisurata su subset rappresentativo
  dichiarato (27 file, superset fast suite): 233 passed/7 skipped,
  21,78% combinato (statement 23,07%, branch 16,61%; src 18,70%,
  hooks 42,69%, message_submit 0%). Gate CI fail_under=19,5
  (misurato-2) in pyproject, coverage==7.14.0 pinnata; numero del
  subset, non confrontabile con 81% suite completa di maggio.
- Mypy strict pieno per override lotto 1 (13 moduli: 6 hook
  audit/gate/on_error/subagent/turn_end/health + core db/memory/
  memory_tiers/session/defense/config/sudo_manager): 0 errori.
  Globale = bundle strict 2.5.0 esplicito meno warn_return_any/
  warn_unused_ignores; strict=true in override trapela globale
  (verificato), bundle elencato flag per flag. Hooks strict
  88->45 (message_submit 33 + test_hooks 12 fuori lotto); src
  strict pieno 26/15 file fuori lotto. CI mypy bloccante.
- Report docs/55-fase35-coverage-mypy-strict.md. Nessun push (Fase 45).

## Fase 36 — boilerplate MCP mcp_common (2026-12-22)
- `fang_mcp_common` evoluto retrocompatibile (266 LOC): serve()
  dichiarativo con TOOLS (required sottoinsieme, schema dict, alias),
  errori JSON-RPC uniformi (-32700 id null, -32600, -32601, -32602
  unknown tool), isError MCP, ping, timeout tools/call SIGALRM
  (ToolTimeout BaseException), flag --help/--version/--list-tools;
  run_legacy_loop compatibile con i 139 importatori storici.
- Adozione lotti leggeri: 15 server convertiti da handle() a serve()
  (websearch/markitdown/geocoding/arxiv, ponytail/zero-cost/
  tokenflux/prompt-pruner, codebase-map/systemops/snapshot/
  doc-converter, wikillm, autonomy/export), timeout per server.
  handle() in profilo 5.517->4.818 LOC (-699), server convertiti
  1.574->1.032 LOC, tools/list identica 14/15 (arxiv fix schema
  str->string). Fix: zero_cost tool sconosciuto, snapshot limit da
  arguments. Contratto 96/96 baseline e finale, test Fase36 9 passed,
  fast suite 83/3. Residui: 64 legacy in profilo, core pesanti con
  loop proprio, mcp_base da assorbire.
- Report docs/56-fase36-boilerplate-mcp.md. Nessun push (Fase 45).

## Fase 37 — Task Observer adattato + facciata log JSONL core (2026-12-22)
- Facciata `fang_log` stdlib-only (src/fangbridge/utils/): campi fissi
  ts/level/event/component/session, extra sanitizzati anti-segreti/prompt
  (chiavi sensibili redatte ricorsivamente, pattern segreto ripuliti,
  troncamento), stderr default (mai stdout MCP), file 0600, fail-open.
  structlog resta fuori (decisione stdlib-only).
- Migrazione opportunistica core: `utils/logging.py` shim su fang_log
  (API/file storici, fix filtro livelli invertito che scartava
  WARNING/ERROR), call-site scheduler/config_loader/webui diretti;
  hook audit/turn_end/subagent_tracker su fang_log con schema legacy
  preservato e fallback storico. MCP non toccati (big-bang vietato).
- Task Observer adattato: `scripts/fang-task-observer` + skill
  fangbridge-task-observer; log locale logs/task-observer.jsonl 0600,
  checkpoint fine fase, proposte proposed revisionabili, decisione
  solo operator append-only, subagenti solo report (scrittura respinta),
  nessuna auto-modifica (decide applied=false). Primo checkpoint reale
  a fine fase; ratio azionabili da valutare Fase 48.
- Test Fase37 15 passed (canarino zero segreti/prompt), subset CI
  257 passed/7 skipped, mypy src 58 file 0 + strict fang_log/hook 0,
  ruff pulito. Report docs/57-fase37-task-observer-log.md. Nessun push.

## Fase 38 — Serena benchmark vs codebase-memory (2026-12-22)
- Serena non installata: assente con uv/uvx/pyright; catena
  ufficiale (uv + CPython 3.13 + 32 dep pinnate + pyright via uvx,
  download verificato >=36,8 MB transitive/CPython esclusi) non
  leggera su RAM 3,4 GB/swap 93%, precedente Promptfoo Fase 34.
  Sicurezza registrata: interfaccia tools mai REPL (read_only non
  limita il REPL v2), read_only, dashboard/reporting/memoria/shell
  off, niente activation_command. Blocco in REGISTRO-SCARTI.
- Baseline codebase-memory 0.9.0 su export tracciati 8d9cd98:
  indice fast 5,94 s/RSS picco 486 MB, 8.880 nodi/42.681 archi;
  schema MCP 8 tool ~2.906 token stimati, RSS server 26 MB;
  14 task 13/14 corretti 1 parziale (recall file 8/10), 0 errori,
  mediana ~849 token/task, latenza mediana ~0,015 s. Script
  riproducibile scripts/benchmark_codebase_memory.py + test Fase38.
  Report docs/58-fase38-serena-benchmark.md. Nessun push (Fase 45).

## Fase 39 — Lean LSP MCP minimo profilo matematica (2026-12-22)
- Toolchain assente e non installata: download ufficiale ~0,5 GB
  (v4.30.0 asset linux ~496 MB) su RAM 3,4 GB/swap 95%, precedenti
  Fasi 34/38 a ~37 MB; Mathlib esclusa. Blocco in REGISTRO-SCARTI.
- Server `fangbridge-lean` stdlib 7 tool: status/diagnostics/
  goals/hover read-only via LSP effimero (solo progetto pinnato,
  cap/timeout, env ripulita), build/run/search gate chiusi di
  default (env FANG_LEAN_ALLOW_* + L1 ask), search solo locale,
  remoto non implementato. Senza backend: backend_unavailable
  tipizzato, mai falsa verifica. Protocollo LSP verificato via
  mock nei test.
- Progetto `lean-minimal/` pinnato leanprover/lean4:v4.30.0,
  nessuna dipendenza, lemma Kaprekar 6174 per decide + controllo
  sorryAx commentato: baseline dichiarata, non verifica eseguita.
- Profilo matematica 4 server (lean experimental, config runtime
  gitignored), catalogo 116 disabled, trigger A potential 0,80
  prima del simbolico. Report docs/59-fase39-lean-lsp.md.
  Nessun push (Fase 45).
## Fase 40 — ADR leggeri + Sphinx build-check + SBOM/provenance L1 (2026-12-22)
- ADR numerati in `docs/adr/` da 0005 (continuita' legacy
  0001-0004, 0003/0004 mai scritti e rimossi dal toctree):
  processo, D1 pulseengine fuori repo, D2 edges SQLite, D3
  ono-sendai rinvio, non-fare chiusi, SBOM L1, Sphinx build-check.
  Indice + template MADR minimo; DECISIONS resta registro storico.
- Sphinx: sorgente canonica `docs/source/`, duplicata stale
  `docs/conf.py`+`docs/index.md` rimossa, `docs/_build/` fuori da
  git (40 file untracked, restano su disco), autodoc con sys.path
  src, docstring math_utils corretta per RST. Build locale -W
  verde (sphinx 8.2.3, myst-parser 5.2.1 in venv /tmp; sistema
  PEP 668 senza myst) e step CI -W; pin in requirements-dev.
- SBOM: `sbom.json` canonico rigenerato deterministico da
  requirements.lock (8 componenti pin+hash) con generatore stdlib
  `scripts/generate_sbom.py` (niente pip/rete; wrapper .sh senza
  installazioni), `reports/sbom.json` stale maggio rimosso,
  provenance L1 locale `docs/provenance-l1.json` (commit, builder,
  timestamp, hash), docs/sbom.md corretto (via SLSA L2 mai
  esistito), CI `--check`. Report docs/60. Nessun push (Fase 45).

## Fase 41 — OTel GenAI schema export JSONL (2026-12-22)
- Mapping allowlist-only di 6 sorgenti JSONL esistenti (gateway/
  router, turn_usage, routing, mcp_calls, proactive, negation-audit)
  verso schema stabile fangbridge.otel-genai/1 (attributi gen_ai.*
  standard + namespace fangbridge.* dichiarato), stdlib-only in
  src/fangbridge/utils/otel_genai.py, CLI scripts/fang-otel-export.
- Export off di default (--enable o FANG_OTEL_GENAI_EXPORT=1), file
  locale 0600, nessuna rete/collector/dipendenza; zero prompt/
  segreti (features/testi errore scartati, sessione solo hash,
  events sempre vuoti), test canarino. ADR 0012. Report docs/61.
  Nessun push (Fase 45).

## Fase 42 — marimo + OR-Tools opt-in (2026-12-22)
- marimo 0.26.1 (wheel ~38,6 MB + ~17 dep) e OR-Tools 9.15.6755
  (wheel cp314 ~29,8 MB + pandas/numpy/protobuf) assenti e NON
  installati su RAM 3,4 GiB/swap quasi pieno (precedenti 34/38/39);
  extra opt-in `notebook`/`ortools` in pyproject, mai runtime,
  fuori lock/SBOM. ADR 0013, blocco in REGISTRO-SCARTI.
- Notebook reattivo `notebooks/kaprekar_marimo.py` (.py rimovibile):
  celle parametri/core/orbita/classificazione esaustiva; senza
  marimo fallback script stdlib dichiarato. Width4: attrattore 6174
  bacino 9990/10000, max 7 passi (esaustivo dimostrato).
- Ottimizzazione discreta `discrete_opt` (schema tipizzato knapsack,
  niente modelli arbitrari): B&B stdlib esatto + path CP-SAT opt-in
  (workers=1) solo se importabile; backend/status/bound/gap sempre
  dichiarati, optimal solo con prova. MCP `fangbridge-ortools`
  experimental in matematica (5 server, catalogo 117 disabled),
  trigger A potential 0,80, CLI `scripts/fang-discrete-opt`.
  Report docs/62. Nessun push (Fase 45).

## Fase 43 — AgenticMemory edges read-only (2026-12-22)
- Prototipo `fang_memory_edges.py` (stdlib): tabella
  `edges(subject,predicate,object,ts,provenance,epistemic_status)`
  stesso SQLite, estrazione deterministica mentions/relates_to
  senza LLM, retrieval FTS5+1-2 hop IDF/hub-cap/RRF pesato.
  MCP `fangbridge-memory-edges` read-only (3 tool) experimental
  disabled in catalogo (118), fuori profilo memoria (7 invariato).
- Bench su copia DB live (live intatto, nessuna tabella edges):
  1.447 archi/104 entita'; known-item masked 61 casi recall@5
  expanded 0,90 < FTS5 0,95, latenza 16,4 vs 0,8 ms. Gate ADR 0007
  NON superato: nessuna promozione, RainEngine resta rinviato.
  Report docs/63. Nessun push (Fase 45).

## Fase 44 — DSPy trigger offline (2026-12-22)
- DSPy assente + LM richiesto: equivalente stdlib offline
  (`evals/trigger_optimizer.py`, NB rescue sul fallback regole,
  selezione CV solo train), dataset anonimizzato dichiarato
  (`evals/trigger_dataset.json`, 182 casi sintetici/eval34; log
  reali senza prompt/esiti, outcomes assente).
- Holdout: candidato 0,8714 vs regole 0,8571 ma 1 critico D
  ("sincronizza" vs pattern `sync`): gate roadmap NON passato,
  artefatto fuori runtime, meta-router invariato. Report docs/64.
  Nessun push (Fase 45).

## Fase 45 — RAG simbolico Kaprekar (2026-12-22)
- Corpus reale `~/kaprekar1`: manifest hash (18 file, 253 chunk:
  129 archivio strutturato + 124 Markdown; esclusi history/
  conversazioni motivati), snapshot `evals/kaprekar_rag_manifest.json`.
  Indice FTS5+simboli+stem IT in memoria read-only, chunk
  teorema/formula, citazioni/source_ids e status/proof_status per
  ogni risultato, Markdown `unclassified_document_text` mai promosso.
- MCP `fangbridge-kaprekar-rag` (3 tool) attivo profilo matematica
  (6 server, contract 6/6), catalogo 119, trigger retrieval specifico
  0,96 prima del generico Kaprekar calcolo. Gate recall@5 0,9667
  (29/30) plain e simboli, miss diversi dichiarati; vettori/
  sqlite-vec non adottati (assenti/pesanti, ADR 0014). Report docs/65.
  Push gestito orchestratore dopo verifica PRIVATE+rotazione remote.

## Fase 46 — llama.cpp benchmark micro-task (2026-12-22)
- Stessi pesi entrambi i runtime (blob GGUF Ollama qwen2.5:0.5b,
  zero download), 8 micro-task sintetici dichiarati, gate prima:
  8/8 entrambi, acc >=7/8, mediana warm <=5 s sotto Ollama.
- Misurato: Ollama 0/8 rifiuto memory-guard (379,7 MiB richiesti
  vs 284,3 disponibili, RAM critica/swap pieno); llama.cpp 8/8
  ma 5/8 corretti, mediana warm 16,99 s/task, picco RSS 206 MB.
  Gate NON passato: nessuna integrazione runtime (demone/MCP/
  profilo/trigger), solo artefatto offline riproducibile
  (evals/llamacpp_*, scripts/fang-llamacpp-bench). Un solo runtime
  locale resta Ollama. ADR 0015, report docs/66. Nessun push.
- Addendum Fase 46: riprova post-riavvio RAM libera entrambi i
  runtime: Ollama 3/8 mediana 4,71 s, llama 5/8 mediana
  10,28/6,37 s (2/4 thread). Gate non passato confermato.

## Fase 47 — pulseengine Rust prototipo fuori repo (2026-12-22)
- D1/ADR 0006 eseguita: prototipo MCP stdio Rust in
  `~/workspace/pulseengine-prototype` (fuori repo), 4 tool read-only
  a semantica identica col baseline Python `fang_mcp_common`.
- Gate dichiarato prima superato con margine (30 run alternati):
  Rust avvio mediano 3,213 ms, RSS 2,416 MB; Python 85,967 ms,
  12,730 MB (26,8x / 5,3x), parita' 5/5. Build cargo -j1 25,18 s,
  picco ~258 MB, binario 499 KB; cache offline serde yanked,
  build online registrata.
- Nessuna wiring catalogo/profili/trigger, migrazione Rust resta
  non-fare: promozione decisione operator Fase 48 (ADR 0016,
  report docs/67). Nessun push.

## Connessioni local-host autostart (2026-12-22, richiesta operator)
- `scripts/fang-connessioni` idempotente con log: Tailscale, ADB,
  Shizuku via ADB, tethering USB/NM (solo device connect, mai
  profili/metriche), Bluetooth associati, KDE Connect, cavo USB.
  Timer systemd user OnStartupSec=30s + avviso/attesa 30s =
  esecuzione ~1 min dopo avvio utente; icona desktop con azioni
  stato/dry-run. Skill connessioni-local-host, trigger meta-router D
  approval, gate L1 ask su azioni rete/device (status/dry-run
  allow). Verifica reale: Shizuku avviato, tethering/KDE ok, BT
  Redmi timeout non fatale. Report docs/68. Nessun push.

## Fase 48 — revisione finale registro/metriche (2026-12-22)
- Coesione: registro scarti completato (Fasi 31/33/35/36/37, connessioni,
  Fase 48), roadmap/TRIGGER aggiornati, catalogo 119 (77/31/8/3) con
  deprecated disabilitati, profili 99 slot/84 unici, core mcp.json 7.
- Metriche: proposte 50 outcome 0, gateway 49 ok 49 tokens/cost 0 non
  strumentati, observer 1 checkpoint. Report docs/69, test
  test_fase48_revisione.py, commit locale nessun push.

## Fase 50 — free-pool quota ledger/outcome (2026-12-22)
- Package `src/fangbridge/free_pool/` tipizzato (contratti §5): DataClass/Outcome/
  Alias StrEnum, Provider/Quota frozen, FreePool Protocol, errori dominio.
  stdlib-only, pool **off di default** (`config/free-pool.toml` `enabled=false`).
- Config fail-closed: `paid_fallback=true`, provider sconosciuto, `max_data_class=
  secret`, chiave inline ⇒ ConfigError. Tutti i provider free `max_data_class=
  public` (privacy non verificata, vincolo §2.5); internal sanitizzato resta
  bloccato finché Fase 51 non verifica ZDR.
- Ledger SQLite fuori repo (0600) con breaker 429/401/403→15min, 402/410→1h,
  5xx/timeout retry limitato, 400 no retry; selezione alias quota finestra;
  sanitizzazione `internal` con canarino segreti; `record_outcome` sul ledger.
- Anti-duplicazione: `write_proposal_outcome` duplicata rimossa; gli esiti delle
  proposte meta-router restano a `scripts/fang-proactive-outcome` (Fase 48).
- Nessun wiring MCP nuovo (free_pool è libreria); contratto profili MCP invariato
  (`scripts/fang-mcp-contract-test` 60/60). Test: free_pool 23 + contract 1
  (+1 smoke opt-in off). mypy/ruff puliti.

## Fase 51 — wiring provider + audit key + capability card (2026-12-22)
- Alias Cloudflare per NOME: `CLOUDFLARE_API_TOKEN` (richiesto da config) →
  `CLOUDFLARE_API_KEY` (fonte segreti), risolto in `free_pool.pool.ENV_ALIASES`;
  `{ACCOUNT_ID}` del base_url risolto da `CLOUDFLARE_ACCOUNT_ID` a runtime.
- Quota Neurons Workers AI: `Quota.neurons_daily` (10.000/giorno), colonna
  `neurons` nel ledger, `neurons_window()`, estrazione da `usage.neurons`
  (verificato esposto: 0.36–1.55/richiesta); se assente = stima dichiarata.
- User-Agent CLI del trasporto (urllib di default respinto da Cloudflare 1010).
- Groq model → `openai/gpt-oss-20b` (verificato free; `llama-3.3-70b-versatile`
  non più free). Tutti i provider restano `public` (ZDR non verificata).
- Context7: profilo web **opt-in** (mai core), npx `@upstash/context7-mcp` via
  `fang-mcp-run`, secret map `Context7 → CONTEXT7_API_KEY`; contract test
  initialize 200. `scripts/fang-mcp-contract-test` → 61/61 (era 60/60).
- Capability card minime statiche `config/free-pool.capabilities.json` (nessun
  framework). Pool `enabled=false` invariato. Report docs/70.
- Test: test_fase51_wiring 13 offline + test_fase51_contract opt-in; smoke live
  4/4 (groq/context7/cloudflare/openrouter); mypy/ruff puliti.
- Pre-esistente: test_fase48 3 vs 7 server — documentato, decisione operator.

## Sotto-fase capability discovery (doc 86, gate PASS, nessun wiring)

`src/fangbridge/capability/` (package stdlib-only, deterministico):

- `contract.py` — `CapabilityCard` tipizzata + validatore; un provider = una
  card (nessuno schema multi-provider generico).
- `registry.py` — adapter dal catalogo esistente (119 voci + classifica A-G +
  card provider Fase 51): 93 card, 34 scarti, 96 alias, 18 privilegiati,
  75 auto_enabled. Nessuna registrazione nuova, nessun path di rete.
- `discovery.py` — router 3 stadi sopra MVP FTS5: alta recall FTS5 → rerank
  strutturale (categoria/profilo/evidenza) → assemblaggio token-budgeted
  (chosen/deferred/blocked). Niente vector DB/embedding/LLM-router.
- `policy.py` — due punti: selezione (MaxRisk/DenyTools) + admission gate
  strutturale sopra L1; immune a prompt-injection, audit JSONL senza segreti.
- `scope.py` — restrizione pura per livello (global<shared<project<session),
  config malformata = ScopeError; D privilegiato solo opt-in.
- `eval_trace.py` — eval etichettata + gate doc86.

- Config: `config/capability-scope.toml` (scope), `config/capability-eval-cases.json`
  (22 casi, fonte dichiarata). Test: tests/test_capability_package.py (14).
- Gate doc86 (docs/71): recall@10 1.0 · schema p95 897 · discovery p95 0.472 ms ·
  zero privilegiati auto · contratto MCP invariato → **PASS**.
- **Nessun wiring runtime**: gate = valutazione, non promozione automatica.
  Attivazione = decisione operator / osservazione Fase 52.

## Chiusura 2026-12-22: manutenzione daily

Manutenzione FangBridge una volta al giorno 04:30, solo token gratuiti
(scripts/fang-manutenzione-daily, gate chiavi API rimosse, passi modello
solo Ollama locale o saltati). Retention programmata con manifest e
grazia 30 giorni (scripts/fang-retention). Connessioni autostart con
avviso 30s e icona desktop. Fase 49 alleggerimento PC completata.
OpenFang disabled/inactive, archivio consultabile (docs/OPENFANG-STATO.md).
Sudo NOPASSWD muse revocato a chiusura; SSH muse resta.
Dettagli: docs/MANUTENZIONE-RETENTION.md, docs/DECISIONS.md.

## Fase 52 preparazione — osservazione free-pool in delay

- `scripts/fang-fase52-report` — runner read-only deterministico (ledger
  `mode=ro`, finestre T0+1/+3/+7/+14, soglie doc85 §3). Test offline
  `tests/test_fase52_report.py` 6 pass, ruff/mypy puliti.
- Flag `enabled=false` invariato (coerente con Fase 50/51): il wiring
  manutenzione non consuma il free-pool né esiste ledger runtime persistente
  cablato → gate tecnico docs/72, nessuna attivazione in preparazione.
- Baseline successo 1.0 (10 ok / 0 errori pre-free-pool), `skipped` neutro.
Dettagli: docs/72-fase52-osservazione.md.

## Fasi59-66 (2026-12-24)
Docs81-89: provider nativi, Free Router, meta-router shadow, qualita, retrieval,
embed shadow, router scored, proxy shadow, osservabilita. Default/shadow separati,
FTS5 default, embed/proxy/scored non live senza gate operator. Runbook docs90.

## Stato corrente integrale Fasi71-76 (2026-12-24, Fase76)

Fonte unica stato: config/component-state.json; drift check
scripts/fang-cohesion-check (doc101). Sezioni storiche sopra (Fase26
core 7/catalogo 115) sono superate da questa: runtime core-lite 3
(codebase-memory, Engram, fangbridge-contract), profilo core 7 opt-in,
catalogo 120 voci (78 active, 31 excluded, 8 experimental,
3 deprecated), profili coding 24/memoria 7/web 9/proattivo 12/
nicchia 14/telefono 2/privilegiato 19/matematica 6/sperimentale 0.
Esterni dichiarati fuori catalogo: Engram, codebase-memory, sys-core,
llm-gateway, fangbridge-meta-router, context7.
Fasi71-76: transcript recall FTS5 redatto + deja-vu blocked (doc96),
compressione reversibile + headroom blocked (doc97), P1 gate registry
10 candidati non installati (doc98), baseline qualita AST + lotto fix
sicuro (doc99), osservabilita outcome/alert (doc100), coesione
docs/registry/contract (doc101). Nessun push/live/default nuovo,
pinning esclusa per sempre, sudo/monitor invariati.

| Componente | Stato | Dettaglio | Doc |
|---|---|---|---|
| core-lite | live | mcp.json 3 server default CodeWhale | docs/95-prepush-capability-3vs7-suite.md |
| core-7 | opt_in | profilo core 7 diagnostics/meta-router/gateway | docs/95-prepush-capability-3vs7-suite.md |
| free-pool-maintenance | live | daily 04:30 solo free, paid_fallback=false | docs/89-fase66-osservabilita.md |
| mcp-free-router | opt_in | Fase60, fuori core-lite | docs/82-fase60-free-router.md |
| meta-router | shadow | shadow decision senza dispatch live | docs/83-fase61-meta-router-shadow.md |
| capability-discovery | shadow | gate PASS, wiring non attivato | docs/95-prepush-capability-3vs7-suite.md |
| embed-shadow | shadow | Cohere primario shadow, Cloudflare fallback, FTS5 default | docs/86-shadow-embed-cloudflare-cohere.md |
| proxy-shadow | shadow | loopback on-demand, no live/default | docs/88-fase65-proxy-shadow.md |
| skill-registry | shadow | FTS5 locale, nessun auto-install | docs/93-fase69-skill-registry.md |
| mcpproxy-go | excluded | osserva: gate RSS/schema FAIL, processo fermato | docs/94-fase70-mcpproxy-shadow.md |
| transcript-recall | shadow | FTS5 redatto interno, nessun transcript reale | docs/96-fase71-transcript-recall-deja-vu.md |
| deja-vu | blocked | BLOCKED_NOT_ENABLED gate download pinnato+hash operator | docs/96-fase71-transcript-recall-deja-vu.md |
| context-compression | shadow | Fase140 reversible opt-in exact/sezioni; prompt-file never | docs/140-compressione-prompt-autoanalisi.md |
| headroom | blocked | BLOCKED_NOT_ENABLED gate wheel pinnata+hash operator | docs/97-fase72-compressione-reversibile-headroom.md |
| p1-candidates | blocked | 10 candidati not_installed/not_registered, gate registry | docs/98-fase73-p1-gate-registry.md |
| quality-baseline | live | scanner AST read-only on-demand | docs/99-fase74-qualita-baseline-lotto.md |
| observability | live | report ledger sola lettura, nessun monitor nuovo | docs/100-fase75-osservabilita-outcome-alert.md |
| cohesion-check | live | drift check docs/registry/profili on-demand | docs/101-fase76-coesione-docs-registry-contract.md |
| openfang | excluded | spento riattivabile, archivio consultabile | docs/OPENFANG-STATO.md |
| webui | excluded | inattiva per decisione operator, bind localhost | docs/COESIONE.md |
| webui-readonly | shadow | Fase255 W2 manifest/arm inerte solo PC loopback 8787 manuale opt-in, legacy server.py excluded non importato | docs/255-webui-manifest-arm-w2.md |
| public-apis-catalog | shadow | Fase243 snapshot public-apis 549fabe MIT 2844 voci FTS offline sponsor esclusi gate per-item | docs/243-public-apis-quarantena-offline.md |
| browser-use-shadow | shadow | Fase261 sandbox bwrap+egress dimostrata negativi, run gate-blocked senza allowlist/LLM, nessun residente | docs/261-browseruse-sandbox-syncthing.md |
| crawl4ai-shadow | shadow | Fase245 opt-in shadow gated PSS misurato, nessun residente | docs/245-external-tools-shadow.md |
| stirling-pdf-shadow | shadow | Fase245 opt-in shadow gated PSS misurato, nessun residente | docs/245-external-tools-shadow.md |
| prompt-audit | shadow | Fase256 audit locale read-only zero-token finding hash segreti redatti nessun auto-apply | docs/256-prompt-audit-provider-purity.md |
| provider-purity | shadow | Fase256 probe PUBLIC dichiarati consentiti cap breaker chiave processo fonte600 config vuota | docs/256-prompt-audit-provider-purity.md |


## Fase77 budget CodeWhale

`budget-policy` live: wrapper headless enforcement duro cap 50k cache-miss/fase, TUI soft config+hook. Doc102.

| semgrep-local | opt_in | CLI regole locali metrics off jobs1 SARIF, venv isolato | docs/103-fase78-semgrep-safedep-optin.md |
| safedep-vet | opt_in | CLI malware-query public senza chiave/cloud, binario isolato | docs/103-fase78-semgrep-safedep-optin.md |

## Fase78 Semgrep/SafeDep opt-in (2026-12-24)

`semgrep-local` e `safedep-vet` opt_in CLI occasionali fuori
core/default/daemon: pin+hash+licenza config/p1-pins.json, wrapper
scripts/fang-semgrep-local (regole locali config/semgrep-rules.yml,
metrics/version off, jobs 1, SARIF) e scripts/fang-safedep-public
(malware-query solo PUBLIC fuori repo, senza chiave/cloud).
Eval doc103: regole 8/8, sintetico precisione 1,0, repo subset
3 finding shell=True, SafeDep malicious 2/2 rilevati, RSS ~123-134
MB. Altri 8 candidati P1 restano blocked. Nessun push, pinning
esclusa.

| diffci-observe | blocked | gate backtest non eseguito, wrapper disabilitato, telemetria off | docs/104-fase79-diffci-dbhub-optin.md |
| dbhub-snapshot | opt_in | MCP stdio snapshot SQLite 0444 mode=ro readonly max_rows proxy allowlist | docs/104-fase79-diffci-dbhub-optin.md |

## Fase79 DiffCI/DBHub (2026-12-24)

dbhub-snapshot opt_in personale semplice fuori core/default:
snapshot 0444 mode=ro, execute_sql readonly max_rows=100,
search_objects, custom fang_tables, proxy allowlist+timeout,
bypass 12/12, schema ~500 tok, RSS ~140MB. diffci-observe
blocked: install isolato pinnato, wrapper observe/select/explain
disabilitato, backtest failure-recall/egress non eseguito in
attesa conferma operator. Doc104, nessun push, pinning esclusa.

| playwright-public | opt_in | CLI public isolato Chrome sistema headless origini allowlist WebMCP off PSS 419MB | docs/105-fase80-playwright-serena.md |
| serena-readonly | blocked | gate RAM PSS 278MB>250 wrapper disabilitato 8 tool read-only schema slim | docs/105-fase80-playwright-serena.md |

## Fase80 Playwright/Serena (2026-12-24)

playwright-public opt_in personale semplice fuori core/default:
@playwright/cli 0.1.27 isolato, Chrome sistema headless sandbox,
profilo in memoria, una tab, origini allowlist con ricontrollo
post-azione, WebMCP/eval/upload/cookie/storage vietati dal
wrapper, output con retention. Eval 5 task public/locali
passati, PSS picco 419MB <=700, unsafe 7/7 rifiutate.
serena-readonly blocked: Serena 2.1.0 GPL processo esterno
isolato, tools interface 8 read-only, dashboard/reporting off,
LSP Python pyright pinnato, schema slim 4324 char, 8/8 call,
zero write; ma PSS 278MB > gate 250MB e codebase-memory resta
~10MB/0,02s init, quindi wrapper disabilitato di default
(FANG_SERENA_ENABLE=1 solo decisione operator). Doc105, nessun
push, pinning esclusa.

| arxiv-subset | opt_in | CLI 3 tool metadati API ufficiale limiter globale 3.1s cache privata TTL7g | docs/106-fase81-arxiv-exa-firecrawl.md |
| exa-public | opt_in | CLI hosted keyless search/fetch solo public nessuna cache persistente | docs/106-fase81-arxiv-exa-firecrawl.md |
| firecrawl-public | opt_in | CLI hosted keyless search/scrape solo public cache privata TTL mai parse/interact/monitor | docs/106-fase81-arxiv-exa-firecrawl.md |

## Fase81 arXiv/Exa/Firecrawl (2026-12-24)

arxiv-subset opt_in personale semplice fuori core/default:
client stdlib API ufficiale, search/abstract/citations da
metadati CC0, limiter globale lock 1 req/3,1s, cache privata
0700/0600 TTL7g cap50MB, niente download/semantic/watch.
exa-public e firecrawl-public opt_in hosted keyless solo
PUBLIC con guard data-class/segreti/URL e contenuto untrusted:
Exa search/fetch senza cache persistente (advanced/agent mai),
Firecrawl search/scrape con cache privata TTL (parse/upload/
interact/monitor mai). Nessuna registrazione/chiave: sequenza
gate operator con stop-carta in doc106. Live public ok, RSS
~31MB, schema wrapper 7 tool ~102 token. Nessun push, pinning
esclusa.

| discoverability | live | catalogo occasionale max3 gate RAM/schema/token/classe | docs/107-fase82-discoverability-coesione.md |
| engram-core | live | Engram slim core search/save, legacy sync solo full env | docs/107-fase82-discoverability-coesione.md |
| kokoro | blocked | TTS on-demand non installato, gate ONNX RTF/RAM/italiano | docs/107-fase82-discoverability-coesione.md |

## Fase82 discoverability/coesione (2026-12-25)
Core instruction compatta unica, tool-catalog 42 voci occasionali con
quando/costo/RAM/schema/classe/gate, fang-discover max3, hook discover,
Engram slim save/search, briefing/capabilities/zero-cost coerenti,
budget explore-public free e TUI 20k miss/sessione delta ledger.
Blocked/heavy conservati ma mai default. Doc109, nessun push, pinning esclusa.

| eval-cascade-context | shadow | Fase83 eval31 cascade/context no-dispatch | docs/109-fase83-piano-eval-cascade-context.md |
| discovery-quality | opt_in | quality gate discovery/skill/memory on-demand | docs/111-fase85-discovery-skill-memory-quality.md |
| launcher-dashboard | opt_in | launcher/dashboard contract read-only loopback | docs/112-fase86-launcher-dashboard-contract.md |
| sandbox-quota | opt_in | profili sandbox + quota planner | docs/113-fase87-sandbox-quota-planner.md |
| gap-check | opt_in | gap Kokoro/code misurati, no install | docs/114-fase88-kokoro-code-gap.md |

| malibu-provider | blocked | candidato shadow PUBLIC 1M/giorno, registrazione operator no carta/eval | docs/115-fase89-provider-free-da-provare.md |
| inferway-provider | blocked | candidato shadow PUBLIC prioritario, quota console/eval da verificare | docs/115-fase89-provider-free-da-provare.md |
| freelm-pool | blocked | benchmark shadow pool locale, pin+hash/sandbox public | docs/115-fase89-provider-free-da-provare.md |
| oneai-provider | blocked | osserva, audit identita/termini/upstream prima spesa | docs/115-fase89-provider-free-da-provare.md |
| janus-agent | blocked | osserva pattern manifest/cooldown/failover | docs/115-fase89-provider-free-da-provare.md |
| prometheus-cli | blocked | osserva pattern pool/cascade, quota aggregata teorica | docs/115-fase89-provider-free-da-provare.md |
| opencode-console | blocked | osserva agente separato public, non provider CodeWhale | docs/115-fase89-provider-free-da-provare.md |
| apinex-provider | excluded | scartato ora top-up/operatore/prezzi anomali | docs/115-fase89-provider-free-da-provare.md |
| mforege-agent | excluded | scartato duplicato maturita limitata | docs/115-fase89-provider-free-da-provare.md |

## Fase89 Provider/agenti free da provare (2026-12-25)

Malibu/Inferway/freelm candidati shadow PUBLIC domani/dopodomani,
blocked finche registrazione operator senza carta (provider), pin+hash/
sandbox (freelm) ed eval quota/tool/latenza/privacy non superati.
OneAI/Janus/Prometheus/OpenCode osservati blocked; APInex/MForege
excluded. Nessuna registrazione/spesa/installazione/live, mai
INTERNAL/SECRET su free/trial, pinning esclusa. Doc115.

| peak-cost-warning | live | DeepSeek peak x2 UTC/Roma wrapper launcher hook, divieto CodeWhale revocato operator 2026-12-25 | docs/116-fase90-avviso-orari-costo.md |

## Fase90 Avviso orari costo elevato (2026-12-25)
DeepSeek peak lun-ven 01:00-04:00 e 06:00-10:00 UTC prezzo doppio,
weekend/festivita cinesi off-peak; Roma inverno 02:00-05:00 e
07:00-11:00, DST gestita. Wrapper/launcher bloccano paid peak e
divieto temporaneo CodeWhale revocato operator 2026-12-25 16:09 CET;
hook TUI avvisa. Free public non bloccato dal peak. Doc116, nessun
push, pinning esclusa.

| roadmap-future | opt_in | roadmap autosufficiente Fasi91-96 gate/exit/test/rollback | docs/117-roadmap-future-fangbridge-codewhale.md |

## Roadmap future (2026-12-25)
Fasi91 provider free, 92 eval/cascade/context, 93 discovery/skill/memory/meta-router, 94 standalone/launcher/dashboard/sandbox/quota, 95 retrieval/voice/code, 96 qualita/sicurezza/backup/maintenance. Documento autosufficiente doc117, nessun live/push senza operator, pinning esclusa.

| vnext-p0-policy | live | vNext R0/R1 policy fail-closed dispatch/cache safe-read | docs/118-vnext-crosswalk-p0-policy-cache-dispatch.md |

## vNext R0/R1 (2026-12-25)
Crosswalk R0-R8 vs roadmap117/Fasi59-90; P0 policy/cache/dispatch
verificati HEAD reale e fix fail-closed remoto, gate concreto,
cache safe-read. Local operator full-access, doc118, pinning esclusa.

| vnext-r2-runtime | live | vNext R2 bounded process health registry MCP lifecycle | docs/119-vnext-r2-process-health-registry.md |

## vNext R2 2026-12-25
Process/health/registry/MCP adapter bounded e lifecycle strict:
docs/119-vnext-r2-process-health-registry.md. Pinning esclusa.

| vnext-r3-intent | live | vNext R3 intent unico confidence negazioni hash parity | docs/120-vnext-r3-intent-routing.md |

## vNext R3 2026-12-25
Catalogo intent unico 18 categorie per hook/meta-router/discovery/src adapter;
route versionata hash, negazioni/ambiguita/safe-read, pre-route hash esatto.
Doc120, nessun push/CodeWhale, pinning esclusa.

| vnext-r4-memory-storage | live | owner separati audit migrazione backup retention dry-run recall budget | docs/121-vnext-r4-memory-storage.md |

## vNext R4 2026-12-25
Engram canonico decisioni, legacy memory opt-in, fangbridge.db audit/read-only, transcript shadow, docs/state, failure ledger. Nessun merge/purge/migrazione reale, doc121, pinning esclusa.

| vnext-r3-r4-residual | live | vNext R3 orchestrator contract concurrency cancellation recursive budget; R4 chmod gate evidence | docs/122-vnext-r3-r4-residual.md |

## vNext R3/R4 residui 2026-12-25
Contract unico, budget finito, outcome_unknown su timeout in-process; DB personali 600 owner-verificato, merge/purge/ingestione solo gate evidence. Doc122, pinning esclusa.

| vnext-r5-gateway | opt_in | vNext R5 gateway free-first quota reservation retry circuit OpenAI SSE contract | docs/123-vnext-r5-gateway-provider.md |

## vNext R5 gateway/provider 2026-12-25
Gateway legacy opt-in free-first, free-pool canonico; paid solo force, disabled mai, quota settle once. Doc123, pinning esclusa.

| vnext-r6-hooks | live | vNext R6 hook bounded resource snapshot observability robusta fail-open | docs/124-vnext-r6-hook-resource-observability.md |

## vNext R6 hook/resource/observability 2026-12-25
Hook runtime condiviso, rotation audit fix, deadline/env/tail bounded, ledger LIMIT/safe/clamp. Doc124, pinning esclusa.

| vnext-r7-packaging | live | vNext R7 packaging wheel src CI vNext cohesion leak-scan mypy ratchet | docs/125-vnext-r7-packaging-ci.md |

## vNext R7 packaging/CI 2026-12-25
Packaging corretto, CI gate reali, mypy success con ratchet esplicito 4 moduli legacy. Doc125, pinning esclusa.

| vnext-r8-e2e | live | vNext R8 E2E offline soak bounded restore drill sintetico hash | docs/126-vnext-r8-e2e-soak-restore.md |

## vNext R8 E2E/soak/restore 2026-12-25
Verify coerente senza rete/CodeWhale, soak/restore sicuri default sintetici. Doc126, pinning esclusa.

| consolidamento-vnext | live | consolidamento vNext R0-R8 prova CodeWhale completa Engram fix PATH/ban preparazione push | docs/128-prova-codewhale-completa-preparazione-push.md |

## Consolidamento finale vNext (2026-12-25)
Test finali e prova CodeWhale minima PASS identita/stato; gap roadmap117 e gate residui espliciti. Doc127, pinning esclusa.

## Prova CodeWhale completa doc128 (2026-12-25)
Matrice discover/skill/meta-shadow/budget/memory/eval/launcher/quota/sandbox/E2E/free-router/P1/Playwright PASS da CodeWhale; Engram save/search id689 PASS dopo fix PATH/sintassi; gap Fasi91-96 BLOCKED gate. Doc128, pinning esclusa, push solo operator.

| inferway-provider | blocked | Fase91 adapter eval shadow PUBLIC registrazione operator | docs/129-fase91-provider-free-shadow.md |
| malibu-provider | blocked | Fase91 adapter eval shadow PUBLIC non-TEE registrazione operator | docs/129-fase91-provider-free-shadow.md |
| freelm-pool | blocked | Fase91 benchmark locale pin hash sandbox | docs/129-fase91-provider-free-shadow.md |

## Fase91 provider free shadow (2026-12-25)
Adapter/eval mock+live-ready, alias shadow-public-eval separato, sequenza registrazione operator stop-carta. Chiavi assenti, nessun live/push, pinning esclusa. Doc129.

| eval-cascade-context | shadow | Fase92 outcome ledger A/B deterministico import run reali | docs/130-fase92-outcome-ab-cascade.md |

## Fase92 outcome/A-B (2026-12-25)
Ledger hash/metadati 600, A/B shadow, cascade/context non promossi senza campioni reali e gate operator. Doc130, pinning esclusa.

| memory-merge-copy | opt_in | Fase93 merge additive copia backup600 conflict | docs/131-fase93-discovery-skill-memory-merge.md |
| skill-registry | shadow | Fase93 trigger derivati max3 injection guard | docs/131-fase93-discovery-skill-memory-merge.md |
| meta-router | shadow | Fase93 cache trust-policy-registry version | docs/131-fase93-discovery-skill-memory-merge.md |

## Fase93 discovery/skill/memory (2026-12-25)
Skill trigger, cache trust version, merge copia dimostrato; DB reali/transcript/vector/meta-router live gate. Doc131, pinning esclusa.

| tui-budget-hook | live | Fase94 checkpoint 70/90/100 warn dinamico | docs/132-fase94-standalone-tui-budget.md |
| budget-policy | live | Fase140 prompt-file/autoanalisi never checklist enforcement | docs/140-compressione-prompt-autoanalisi.md |

## Fase94 standalone/TUI (2026-12-25)
Checkpoint dinamico, launcher/sandbox/quota, limite soft dichiarato. Doc132, pinning esclusa.

| jscpd-clones | opt_in | Fase95 jscpd isolato RSS49MB | docs/133-fase95-retrieval-voice-code.md |
| markitdown-local | opt_in | Fase95 markitdown isolato RSS106MB | docs/133-fase95-retrieval-voice-code.md |
| freelm-pool | opt_in | Fase95 freelm isolato shadow benchmark | docs/133-fase95-retrieval-voice-code.md |
| kokoro | blocked | Fase95 Python incompatibile voice gate | docs/133-fase95-retrieval-voice-code.md |
| diffci-observe | blocked | Fase95 FULL UNSAFE backtest | docs/133-fase95-retrieval-voice-code.md |
| serena-readonly | blocked | Fase95 RAM FAIL disabled | docs/133-fase95-retrieval-voice-code.md |

## Fase95 retrieval/voice/code (2026-12-25)
Opt-in isolati misurati, blocked motivati, embed PUBLIC/FTS5 INTERNAL. Doc133, pinning esclusa.

| quality-security-backup | live | Fase96 mypy109 lock SBOM CI SHA soak | docs/134-fase96-qualita-sicurezza-backup.md |

## Fase96 qualita/sicurezza (2026-12-25)
Ambiente coerente, lock/SBOM/CI pin, soak/restore bounded, maintenance free-only. Doc134, pinning esclusa.

| consolidamento-vnext | live | Fasi91-96 matrice test all-green push prep | docs/135-residui-fasi91-96-test-finale-push.md |

## Residui Fasi91-96 (2026-12-25)
DONE dimostrato, BLOCKED motivati, test all-green subset pertinenti, preparazione push senza push. Doc135, pinning esclusa.

| lazy-integration | shadow | Fase136 self-model L0-L4 selector lazy dry-run admission deterministica | docs/136-analisi-integrazione-lazy-codewhale.md |

## Integrazione lazy CodeWhale doc136 (2026-12-25)
Self-model generato fonti vive, selector dry-run uno alla volta, LLM propone/admission decide; shadow, nessun attach MCP mid-session dichiarato, pinning esclusa.
| ram-manager | shadow | Fase136 budget RAM dinamico PSI swap heavy uno alla volta | docs/136-analisi-integrazione-lazy-codewhale.md |

| lazy-executor | shadow | Fase137 executor allowlist one-shot RAM reservation systemd scope outcome hook shortlist | docs/139-gap-autoanalisi-lazy-executor.md |

## Executor lazy+RAM shadow doc137 (2026-12-25)
Admission deterministica, uno alla volta, unload/release, scope
MemoryHigh/Max/SwapMax/CPUQuota/TasksMax o fallback bounded, ledger
outcome600 senza prompt/output/segreti. Recap matrice sviluppato/
integrato/stato/uso CodeWhale/evidenze/costi/limiti in doc137.
Shadow, nessun push/live/pinning.

## Gap autoanalisi lazy executor doc139 (2026-12-25)
Partizione A/B/C/D esatta, riconciliazione catalogo/componenti, shortlist admitted-first, state-dir approvata, SECRET¬web, metriche e policy boundary. Shadow, nessun push/live/pinning.

## Compressione prompt autoanalisi doc140 (2026-12-25)
Prompt-file/autoanalisi byte-exact never, reversible solo opt-in con
exact retrieval e sezioni preservate, checklist report FAIL, stop
turni/tool/output osservati. Shadow/test, nessun push/live/pinning.

## Autoanalisi Pro output realistico doc141 (2026-12-25)
Budget-policy target8k/cap12k turni6/tool8, pricing/costo wrapper, report metriche autoritative, partition markdown completa. Shadow/test, nessun push/live/pinning.

## Chiusura integrazione skeleton doc142 (2026-12-25)
lazy-integration/budget-policy: skeleton deterministico, tabella A-D generata, prompt v2, Flash autoanalisi. Shadow/test, nessun push/live/pinning.

## Preparazione push doc143 (2026-12-25)
consolidamento-vnext: verifica finale, CI test136-142, test all-green subset pertinenti, pinning esclusa, push solo conferma operator dopo recap. Doc143.

## P2 consolidamento fasi0-4 doc146 (2026-12-25)
consolidamento-vnext: CI hermetic, intent catalog package, path configurabili, lifecycle mirato. Doc144-146.

## Hermetic CI fixture MCP doc147 (2026-12-25)
consolidamento-vnext/lazy-integration: fixture config/examples soli nomi/stati, locale reale precedenza, hook root checkout, self-model fallback esempio. Doc147.

## Hermetic coverage subset doc148 (2026-12-25)
consolidamento-vnext: coverage subset checkout pulito, agents tracciato, memory upsert esplicito, sandbox fail-closed, fixture enabled/disabled. Doc148.

## DSH shadow lazy doc149 (2026-12-26)
dsh-harness: launcher headless opt-in L3 classe C + agent ACP shadow L2 classe B, PUBLIC only, governance admission/RAM/outcome, E1 PASS lento usage UNKNOWN, E2 ACP blocked credenziale, rollback remove verificato. Doc149, shadow, nessun push/live/pinning.

## Uso reale e outcome doc150 (2026-12-26)
eval-cascade-context: dashboard Fase150 multi-ledger privacy-safe, validita campioni, costo UNKNOWN senza usage, readiness executor/meta-router/DSH, checklist operator. Doc150, shadow, nessun push/live/pinning.

## ACI/Plan/Git doc151-152 (2026-12-26)
aci-plan-git: ACI feedback shadow view100/search50/edit-check lint
copia, Plan/Act opt-in piano validate ok operator, Git proposal mai
auto-commit/merge/push. Doc151 analisi, doc152 implementazione,
shadow/opt-in, nessun push/live/pinning.

## Idee provider/cloud/roadmap doc153-155 (2026-12-26)
free-pool/eval-cascade-context: provider e cloud solo shadow/opt-in
PUBLIC con gate operator, roadmap sequenziale outcome reali prima di
promozioni. Doc153 analisi provider, doc154 analisi cloud,
doc155 roadmap integrazione idee 151-154.

## Fase1 uso reale session pack doc156 (2026-12-26)
eval-cascade-context: dashboard aggiornata, session-pack 10 task reali PUBLIC/INTERNAL, rubrica qualita/verifier, domande minime operator, nessun outcome sintetico/promozione/push. Doc156.

## Frontend session reale doc157 (2026-12-26)
launcher-dashboard: evidenze tecniche avvio/auth/reconnect/stop su porte isolate, nessun secondo stato/residuo; qualita operator1 registrata doc158, approvazione E2E non dimostrata, nessun outcome sintetico/promozione/push. Doc157.

## Frontend outcome dashboard doc158 (2026-12-26)
eval-cascade-context/launcher-dashboard: outcome id14 pro/internal ok qualita1 critico no treatment, dashboard validi11, readiness invariata non eleggibile; base esperienza precedente confermata, shadow resta shadow. Doc158.

## OpenRouter tier verify doc159 (2026-12-26)
free-pool: fascia50/giorno dimostrata da /api/v1/key, account training/ZDR non esclusi, payload canonico provider.data_collection=deny PUBLIC only, legacy gateway dichiarato non governato, nessun outcome/promozione/push. Doc159.

## OpenRouter outcome dashboard doc160 (2026-12-26)
free-pool/eval-cascade-context: outcome id15 free_public/public ok qualita1 critico no treatment, dashboard validi12, readiness non eleggibile; free PUBLIC only deny, shadow resta shadow. Doc160.

## Batch session-pack doc161 (2026-12-26)

cohesion/discover findings[], mypy fix copia, memory plan97/0 conflitti, ACI/plan/git proposal, maintenance daily free, DSH skip default. Outcome solo dopo operator. Doc161.

## Batch outcome doc162 (2026-12-26)

eval-cascade-context/free-pool: session-pack10/10, 7 ok batch qualita1, DSH skip escluso validi, dashboard19 control6/treatment13 readiness non eleggibile. Doc162.

## Gate chiusura doc163 (2026-12-26)
consolidamento-vnext/eval-cascade-context/free-pool: mypy skill_registry fuori ratchet, memory merge reale 86 inseriti integrity ok backup600, freelm A/B PUBLIC pari free-pool, maintenance free-only, cloud non necessario, DSH fermo. Doc163.

## Fase registrazione operator doc164 (2026-12-26)
free-pool: Inferway/Malibu/AI21/Baseten solo registrazione operator no-card EU privacy, chiavi secrets.env600, eval PUBLIC e gate promozione. Doc164.

## Chiusura fase sviluppo doc165 (2026-12-26)
consolidamento-vnext: sviluppo chiuso sulle evidenze, residui espliciti registrazione operator/promozione outcome/maintenance temporale/metriche 4 gennaio 2027/DSH/cloud/blocked. Doc165.

## Fase167 Wolfram/AXLE/SymPy governati (2026-12-26)
math-formal: Wolfram opt-in L3 PUBLIC evaluator gate operator quota UNKNOWN, AXLE shadow PUBLIC chiave operator niente share_url, SymPy locale shadow parser AST bounded INTERNAL locale SECRET negato. Catalogo84 componenti65 docs80-167. Doc166/167.

## Fasi168-172 Capability Atlas broker unico (2026-12-26)
capability-atlas: Atlas card capability85/componenti66/MCP120/profili11/skill288/provider, indice compatto, attivazione chat plan/activate/use/deactivate scope task, MCP restart checkpoint/ritorno core-lite attach non dimostrato, full-access esplicito configurabile, SECRET mai web, nessuna promozione default. Catalogo85 componenti66 docs80-172. Doc168-172.

## Fase175 meta-router ibrido MCP shadow (2026-12-26)
metarouter-mcp: skill light + MCP shadow 5 tool fang_search/show/plan/use/status adapter capability-atlas, schema1255char/~314tok PSS18,7MB RSS29,7MB, profilo metarouter experimental dichiarato mai core-lite, operator_ok shadow/opt-in scope task, SECRET mai web/free/skill, output cap8000, CLI fang-capability fallback, rollback rimuovi entry profilo. Catalogo86 componenti67 MCP121 profili12 skill289 docs80-175. Doc173-175.

## Fase177-178 pacing MCP + P1 (2026-12-26)
metarouter-mcp pacing nomi prefissati/batch/envelope compatto exact handle, A/B miss-43% vs Atlas qualita 8-9/9 keep shadow; P1 schema audit subset codebase-memory -37% shadow, hook cap700, context manifest. Catalogo86 componenti67 docs80-178. Doc176-178.

## Fase180 pattern gateway locali + Fase181 preparazione P2 (2026-12-26)
gateway-patterns: fingerprint/rug-pull fail-closed, profili dichiarativi Atlas, registry/bundle quarantine offline, audit privacy-safe, isolamento selettivo piano; nessun gateway residente/secondo vault. Fase181 solo preparazione P2 card esempi/anti-uso/failure/fallback/p95/decay e skill precision/conflict aggiornata MCP stateless/gateway. Catalogo87 componenti68 docs80-181. Doc179-181.

## Fase182 P2 card skill (2026-12-26)
p2-card-skill: card v2 esempi/anti-uso/failure/fallback/p95/decay/definition-hash/protocol/profile, skill precision/conflict max1 escalation, dataset36 dichiarato A/B selezione, shadow nessuna promozione default/push. Catalogo88 componenti69 docs80-182. Doc182.

## Fase183 P3 MCP shadow (2026-12-26)
mcp-shadow-p3: conformance stateless2026 discover/meta legacy fallback list cache definition-hash drift MRTR/cancel outcome_unknown, Skills digest approval shadow, Tasks solo dichiarata, OAuth direct issuer/CIMD no plugin, A/B protocollo -1 turno +124 token-proxy PSS16,4MB errori0 keep shadow rollback legacy/core-lite. Catalogo89 componenti70 docs80-183. Doc183.

## Fase184 sessione persistente budget (2026-12-26)
budget-hook: rimossa regola nuova chat/session fresca da cap interattivo 20k miss (sotto costo freddo 1-2 turni, STOP iniettato ogni messaggio); soglia soft 250k solo alert/checkpoint+auto-compact10%, stessa sessione multi-turno, cap duro solo wrapper headless Muse. Test77/82/94 14 OK, prova Flash resume stessa sessione parola codice richiamata. Docs80-184. Doc184.

## Fase185 Manus task shadow PUBLIC (2026-12-27)
manus-task-shadow: API v2 task asincrono lite privato clear-connectors PUBLIC only, cap crediti locale 100/task 300/giorno 1500/mese ledger600 output untrusted, chiave operator assente bloccata gate, mock senza rete/crediti, nessuna promozione default/push. Catalogo90 componenti71 docs80-185. Doc185.

## Fase186 Inferway eval live shadow PUBLIC (2026-12-27)
inferway-provider: chiave operator installata secrets.env600 backup600 upload rimosso, free daily1.5M token-equivalents Qwen4 35B-A3B Uncensored + pack20M scade2027-01-25, eval adapter PUBLIC 3/4 usage518, models200 streaming OK usage48 tool-calling reale OK usage217, stato shadow PUBLIC nessuna promozione live/default/push. Catalogo90 componenti71 docs80-186. Doc186.

## Fase187 Malibu eval live shadow PUBLIC (2026-12-27)
malibu-provider: chiave operator secrets.env600 backup600 upload rimosso, quota API 1M/day remaining999323 balance0, adapter eval0/4 HTTP429 all_providers_busy, models200 tool OK usage263 streaming OK usage291 latenza23-29s, PUBLIC only mai INTERNAL/SECRET/PII community non-TEE, shadow nessuna promozione/push. Doc187.

## Fase188 AXLE eval live shadow PUBLIC (2026-12-27)
axle-lean: chiave operator secrets.env600 backup600 upload rimosso, environment lean-4.28.0, check valida OK verify_proof OK sorry failed_declarations[t] con wrapper ok corretto a richiedere failed vuoto, share_url vietato, quota UNKNOWN, shadow nessuna promozione/push. Catalogo90 componenti71 docs80-188. Doc188.

## Fase189 Baseten eval live shadow PUBLIC (2026-12-28)
baseten-provider: chiave operator secrets.env600 backup600 upload rimosso, Model APIs DeepSeek V4 Flash models200/26 eval PUBLIC json/reason/tool/stream OK adapter3/4 usage1104, crediti iniziali importo/saldo/budget Enforce console da confermare, mai dedicated/training, shadow nessuna promozione/push. Catalogo91 componenti72 docs80-189. Doc189.
lane-allocator: Fase206 allocatore corsie shadow bypass deterministic free PUBLIC locale INTERNAL evidence300 meta-router occasionale Atlas max3 gate promozione beneficio >=10% nessuna regressione min10 coppie zero-pay rollback core-lite. Catalogo92 componenti73 doc206.
lane-allocator-public10: Fase209 altre5 coppie PUBLIC Inferway free evidence+skeleton gate token totali mediano +33,6% qualita .50->.90 latenza -57,2% turni0 critici0 eligible non promosso gate operator; Fase210 adozione config/gate token totali solo cella PUBLIC evidence+skeleton shadow promoted=false. Doc209-210.

capability-passport: Fase208 passport misurato shadow DeepSeek CodeWhale provider tool probe locali zero-pay envelope egress negative TTL Atlas allocatore gate promozione beneficio >=10% nessuna regressione rollback core-lite. Catalogo93 componenti74 doc208.
lane-allocator-public-promoted: Fase211 operator attiva sola cella PUBLIC evidence+skeleton promoted=true gate token totali33,6% qualita.50->.90 latenza-57,2% critici0; mode shadow globale INTERNAL/SECRET/bypass/critical invariati rollback promoted=false. Doc211.

## Fase214 ledger unico passport TTL + Fase215 cella INTERNAL discovery (2026-12-28)
unified-ledger: append-only 600 outcome/provider/executor/budget/lane/passport import idempotente sorgenti read-only backup600 dashboard celle TTL free-pool gate da ledger; passport locali refresh probe ok provider cached stale dichiarato. internal_complex_discovery: 10 coppie zero-pay token mediano +80,9% qualita pari critici0 latenza +1661% FAIL eligible=false promoted=false shadow; INTERNAL semplice bypass, PUBLIC promossa invariata. Catalogo94 componenti75 doc214-215.

## Fase216 cache Atlas disco + re-run gate INTERNAL (2026-12-28)
load_or_build_atlas cache slim fuori repo700/600 fingerprint mtime/size 639 sorgenti config/MCP/skill dir+file/ledger/moduli/data, validazione stat lista salvata, payload card-array hay precomputata; broker search/list/index/status+hook+cell_eval cached, show/plan/activate/use Atlas completo fresco. Hit load 29-35ms<50, miss build ~0,8-1,0s, CLI warm ~0,44s import dichiarato. Re-run fase216d 10 coppie zero-pay ledger unico: token +80,9% qualita pari turni pari critici0, latenza +32,9% FAIL eligible=false promoted=false shadow; scelta operator promuovere accettando +1,4ms/query o restare shadow. Doc216.

## Fase217 piano212 Fase1 manifest test CI lotto1 (2026-12-28)
fang-ci-manifest generate/check config/ci-test-manifest.json 355 test in_ci_any102 fuori253 categorie euristiche dichiarate; lotto1 critico hermetico 10 file/47 test in gate CI, coverage fail_under invariato; matrice Python 3.11/3.14 scelta operator aperta. Doc217.

## Fase218 piano212 Fase2 mappa rischio MCP audit (2026-12-28)
fang-mcp-risk-map 202/202 tracciati Git (2 moduli locali gitignored *secret* fuori mappa/repo) system29 network47 write66 read61 helper1 shell_true37 sudo9, ruff E722204/S602123 baseline ratchet CI check --ruff scende solo; audit negativi executor/lane/passport INTERNAL-SECRET mai free/web test_fase218; nessun modulo live/default. Doc218.

## Fase219 promozione INTERNAL discovery eccezione latenza (2026-12-28)
operator promuove internal_complex_discovery solo complessa Atlas max3: token+80,9% qualita/turni pari critici0, latenza relativa+32,9% FAIL eligible=false resta, eccezione assoluta1,4ms<=2,0ms promoted=true; semplice bypass/deterministic SECRET blocked mode shadow rollback promoted=false. Doc219.

## Fase220 matrice Python + lotto2 test CI (2026-12-28)
CI 3.12/3.13/3.14 classifier/requires>=3.12 ruff py312, 3.11 non dichiarato finche dev-lock/CI non provano; lotto2 14 gateway/router critici in gate path hermetici test router overlay learned vNext manifest batch2. Doc220.

## Fase221 MCP system quality ratchet (2026-12-28)
27 moduli system ruff E72264/S60267 mypy244/16file baseline quality_baseline_system check --quality CI scende solo; fix shell/sudo per modulo finestre successive nessun live/default. Doc221.

## Fase222 piano219 A footprint PSS safe-mode (2026-12-28)
footprint-safe: PSS smaps_rollup confini residente/core/on-demand/desktop scenari Atlas cache506ms no-cache1467ms lane~440ms safe-mode read-only drill4,575s<=60 invarianti data-class, residente~4MiB desktop Chrome~905MiB CodeWhale TUI gap dichiarato, baseline config budget150 proposto non bloccante gate operator. Catalogo95 componenti76 doc222.

## Fase223 piano219 B CI nightly ratchet test-select (2026-12-28)
ci-safety: manifest359 inCI120 fuori239 critical0 nightly6 lotti223 behavior+historical quarantena slow12 obsolete4 failure visibile coverage ratchet19,5 tol0,25 test-select AST fallback policy. Catalogo96 componenti77 doc223.

## Fasi224-226 piano219 C/D/E governance KPI docs vivi (2026-12-28)
governance-kpi: superficie residente/warm/frozen/blocked one-in-one-out solo residente KPI ledger decisioni docs vivi6 indice fasi link-check archive/sync pubblico gate operator. Catalogo97 componenti78 doc224-226.

## Fase227 budget150 osservabile + run celle promosse (2026-12-28)
budget150: limite residente 150 MiB osservabile non bloccante, alert/KPI
senza azioni automatiche; 5 run reali zero-pay per cella promossa PUBLIC
evidence+skeleton e INTERNAL complex discovery, critici0, nessun nuovo
gate promozione. Catalogo97 componenti78 doc227.

## Fase228 sync pubblico licenze htmx SBOM (2026-12-28)
sync-pubblico: htmx 1.9.12 vendored attribuito Zero-Clause BSD (0BSD),
SBOM completo deterministico (dev lock, extras, Rust, CI, toolchain,
htmx con hash), pipeline sync curato allowlist/redazioni/doppio scan/
manifest con gate operator prima di ogni pubblicazione. Catalogo97
componenti78 doc228.

## Fase230 registro scarti AirLLM Sarashina (2026-12-28)
AirLLM scartata (router commerciale pay, nessun free; OSS locale GPU/
VRAM, local-host CPU 3,3 GB inadatta) e Sarashina scartata per decisione
operator (solo residenti Giappone, non GDPR/EU, training use); nessuna
registrazione/chiave/wiring, nessun componente/catalogo aggiunto.
Catalogo97 componenti78 doc230.

## Fase233 provider EU/anonimi Munito Regolo Kilo Pollinations (2026-12-28)
Munito EU free1M/day chiave assente registrazione operator telefono no carta; Regolo Italia trial30gg chiave assente timer not_started stop scadenza no auto-paid; Kilo anonimo modello pinnato recursive/flint-v1.1:free probe200 usage71 cost0 PUBLIC pubblicabile; Pollinations coda notturna manutenzione daily max3 pacing45s cap100 PUBLIC pubblicabile; AI Horde scartata volontari. Catalogo101 componenti82 passport19 doc233.

Componenti Fase233: munito-provider regolo-provider kilo-provider pollinations-night.

## Fase234 provider free token tabella completa (2026-12-28)
Tabella completa provider free token FangBridge/CodeWhale: attivi/live,
shadow con chiave o anonimi, opt-in, Munito/Regolo in attesa chiave
operator, scartati/blocked con motivi; limiti e modelli da config/catalogo/
passport verificati, valori segreti mai registrati. Catalogo101
componenti82 passport19 doc234.

## Fase235 provider doc manutenzione daily alert (2026-12-28)
Doc234 tenuto aggiornato: check locale zero-token nella manutenzione
daily 04:30, fingerprint sorgenti, scadenze Inferway pack2027-01-25 e
Regolo trial, TTL passport, verified_on45d, chiavi Munito/Regolo/Baseten
per nome, unknown saldo/quota; blocco generato doc234 solo a cambiamento
materiale, alert dedup stato600 fuori repo, nessun nuovo timer/spesa.
Catalogo101 componenti82 passport19 doc235.

## Fase238 provider nuovi integrazione shadow (2026-12-28)
BlockRun anonimo + FreeInference/Zhipu/Merkium/Raon/OpenTyphoon/Plugsky/
Mixlayer/Agnes/NovAI shadow PUBLIC pubblicabile chiave operator assente;
observe LLM.kiwi/SEA-LION/BeatAPI/NLP/SiliconFlow-intl; scartati Kado/
Logfare/universita affiliazione/iFlytek/SiliconFlow-cn/ModelScope.
Catalogo111 componenti92 passport29 doc238.

Componenti Fase238: blockrun-provider freeinference-provider zhipu-bigmodel-provider merkium-provider raon-provider opentyphoon-provider plugsky-provider mixlayer-provider agnes-provider novai-provider.

## Fase239 Munito eval live shadow (2026-12-28)
Chiave operator installata secrets600 backup600 upload rimosso; models200/11 eval3/4 usage421 tool-schema/streaming OK totale753 token free; shadow PUBLIC EU ZDR dichiarati, nessun default, promozione gate outcome operator. Catalogo111 componenti92 passport29 doc239.

## Fase240 system hands/ssh/apt + lotto4 test (2026-12-28)
apt argv-only allowlist password solo stdin pacchetti validati; hands
meminfo/disk/urllib systemctl validato; ssh accept-new host/path
validati shlex.quote remoto; shell_true36->33 E722203->181 S602122->111
system41/55 baseline abbassata; lotto4 14 file gate+coverage manifest
371 inCI150 gate109 coverage140; ledger287 outcome161 celle promosse
invariate critici0; sync238-240 candidato gate operator; key fondo lista.
Catalogo111 componenti92 passport29 doc240.

## Fase247 — web-sanitize + evening-queue (2026-12-28)
- web-sanitize shadow: sanitizzazione web deterministica zero token,
  quarantena injection, integrata Crawl4AI; doc247.
- evening-queue shadow: coda serale seriale approvata operator, report
  mattutino, merge manuale, push/deploy vietati; doc247.
- FreeLLMAPI/FireClaw-MoJo/Firecrawl-self-host scartati;
  Sleepytoken/DroidPod/FireClaw-proxy observe in REGISTRO-SCARTI.

## Fase250 — Monty sandbox + reverse quarantena (2026-12-28)
- monty-sandbox shadow: code-mode host fetch_text PUBLIC, BrowserUse diretto bloccato.
- reverse-api-quarantine blocked: installed=false, HAR SECRET, gate per-item operator.

## Fase252 Batch A dbus/chrome/governance (2026-12-29)
claw_dbus/dbus_bridge/chrome_manager zero shell argv validati session-bus default system esplicito, chrome /proc+segnali pid propri niente pkill/memory-scrape; governance catalog_status underscore/hyphen null188->85, ruff/mypy fail-closed, baseline S602 globale95/system39 mypy200/16 shell_true30; nessun live/default. Doc252.

## Fase253 Batch B diag/os hardening (2026-12-29)
fangbridge_os/diag zero shell argv fissi, unit validata restart solo fangbridge-* user, limiti clampati, notify icon/urgency allowlist, UFW/AppArmor senza escalation, diag probe fissi senza input, mcp_diag metadati-only log700/600 niente bare except; diag resta system per stem esatto, baseline shell_true28 sudo7 S602 globale93/system37 E722 globale180 mypy200/16; nessun live/default. Doc253.

## Fase254 Batch C android hardening (2026-12-29)
fangbridge_android zero shell remota: android_shell rimosso 24->23 tool, argv fissi adb/KDE, device/package/coordinate/filtri/path validati, device multipli fail-closed, testo typing charset dichiarato, Syncthing chiave env/fonte600 processo-only assente fallback CLI dichiarato, adb-sync basename anti-traversal; mypy system 200/16->166/15 shell_true28 sudo7 S60293/37 E722180/41; nessun live/default core-lite invariato. Doc254.

## Fase256 prompt-audit + provider-purity (2026-12-29)
prompt-audit shadow read-only zero-token locale istruzioni/skill/hook/
schemi, finding deterministici file:line hash, segreti redatti conteggi,
keep-list portante, nessun auto-apply/rete/modello; provider-purity
shadow solo PUBLIC payload costanti, dichiarati/consentiti + --operator-ok
+ cap o zero chiamate, chiave solo processo fonte600 origine HTTPS
allowlist redirect negati breaker, config vuota di default; componenti
esterni report253 scartati/observe in REGISTRO-SCARTI; nessun
live/default core-lite invariato. Catalogo122 componenti103. Doc256.

## Fase257 Kaggle analisi + Freebuff scartata (2026-12-29)
Analisi documentale senza registrazione/token/installazione:
Kaggle OBSERVE candidato shadow gated (MCP ufficiale read-only
PUBLIC dietro broker allowlist unico candidato; kagglehub/CLI
one-shot isolato cap+license check; GPU T4 x2 solo PUBLIC
privato internet-off ledger quota; mai INTERNAL/SECRET, token
KGAT completo solo fonte600); kaggle-mcp-server terzi scartato,
timsch11 observe pattern; Freebuff SCARTATA ads/training/
vendita dati/ToS no wrapper-headless/duplicazione CodeWhale.
Nessun live/default core-lite invariato. Doc257.

## Fase258 pattern Gocker shadow (2026-12-29)
Nessun Gocker/Docker socket/installazione: boracomet observe macchina
separata, lunguini/TUI/log scartati local-host, didattici solo checklist.
Pattern shadow deterministici locali fang-deploy-patterns: deploy
plan/diff manifest senza segreti redatto hash apply mai automatico,
health/rollback plan gated non distruttivo, preview TTL 60-86400
sintetico public loopback, template systemd socket activation
loopback nessun daemon default, PSS scenari panel+runtime+app+build
completi, profili sandbox shared bwrap/hybrid podman-rootless-opt-in/
full macchina separata. Negativi segreti/socket/auto-deploy/TTL.
Nessun live/default core-lite invariato. Catalogo123 componenti104.
Doc258.

## Fase259 miglioramenti nativi shadow (2026-12-29)
Cinque pattern nativi deterministici locali zero-token shadow
fang-native-shadow: causal-edges ledger append-only hash-chain
relazioni/evidenza cicli rifiutati; failure-fix solo verificato
test passed FTS5 locale stale escluso suggerimento gated; context
settlement receipt soli hash stale/budget mai contenuto SECRET
rifiutato prima dell'hash; prefix audit byte-stabile volatile/
ordering/normalizzazione + verifier ladder L0-L4 contigua fresca
promozione mai automatica; dynamic need search sessioni read-only
filtri TTL/scadenza redazione SECRET escluse mai indicizzate.
Cache-maximal e KVHawk/superfact AST: gate domani 2026-12-30
rivalutare con crediti/ricreazione nativa, non implementati ora.
Nessun live/default core-lite invariato. Catalogo128 componenti109.
Doc259.

Componenti Fase259: causal-edges-ledger failure-fix-fts5 context-settlement prefix-audit-ladder dynamic-need-search.

## Fase260 Batch D sentinel/code_agent hardening (2026-12-29)
sentinel zero shell argv fissi niente escalation/credenziali: distruttive
(autoheal/rollback/restart rete/auto-restore) inerti senza operator_ok+plan
allowlist, autoheal solo triggerate, docker/ollama-restart ritirati,
rollback solo backup allowlist no-symlink con pre-backup700/600, probe
Ollama loopback opener no-proxy/no-redirect, niente egress diagnostica;
code_agent self_repair ritirato inerte fuori tools/list, letture solo
radici allowlist estensioni cap sensibili in ogni componente path
traversal/symlink-escape rifiutati, review deterministica default AI
solo include_ai=true gateway argv fisso nessuna chiave nel modulo;
code_agent resta system per stem esatto; baseline shell_true26 sudo6
E722 globale141/system2 S60257/1 mypy166/15; catalogo128 componenti109;
nessun live/default core-lite invariato. Doc260.

## Fase261 BrowserUse sandbox + Syncthing opener (2026-12-29)
browseruse_sandbox shadow: bwrap unshare-all clearenv FS ro selettivo
home/repo/segreti assenti job0700 rete loopback no-DNS, systemd scope
solo limiti, egress proxy unix fuori sandbox CONNECT443 allowlist
domini DNS host-side anti-rebinding IP pinnato HTTP/porte/locali 403,
chiave LLM solo host-side dummy dentro POST chat modello/cap allowlist;
runner fang-browser-use-shadow status sandbox, run blocked senza
allowlist/LLM/modello exit3 nulla eseguito, smoke PUBLIC no-LLM gated
allowlist; negativi reali local-host home/segreti assenti dummy-only egress/
DNS negati proxy403 orfani no; agente LLM live non eseguito gate operator.
Syncthing REST opener no-proxy/no-redirect path fissi, raw CLI e path
cartelle rimossi dalle risposte. Catalogo128 componenti109 nessun
live/default core-lite invariato. Doc261.

## Fase262 registro matrix API (2026-12-29)
api-matrix shadow locale offline: inventario completo provider/API/GPU/
tool/MCP/componenti/passport/adapter/env-names/secrets-names e public APIs
quarantena una per una nel JSON; schema validato, regole, gerarchie per
stato/tipo/rischio/classe dati/owner, alias dichiarati, riconciliazione
conteggi/duplicati, campi registrazione carta eleggibilita chiave-nome
quota reset modelli/tool dati training/log egress cap scadenza stato gate
rollback scarti outcome passport catalogo link verifica owner prossima
azione. Kaggle fase Key GPU observe/blocked, Freebuff discarded. Solo nomi
chiave mai valori, nessuna registrazione/chiamata/promozione. Catalogo129
componenti110. Doc262.
