# Matrice di coerenza globale (Fase 26, 2026-12-21)

| Strato | Fonte reale | Stato verificato | Residuo |
|---|---|---|---|
| L0 avviso | istruzioni/skill | attivo fail-open dichiarato | — |
| L1 hook | hooks tool_call_before + audit JSONL | deny/ask/allow verificati Fasi 15/20/21 | fail-open dichiarato |
| L2 CodeWhale | config/settings reali | full-access/never/danger-full-access, doctor probe OK | copie/backup vecchi segnalati doctor |
| L3 policy remota | policy.toml | default-deny, shell_exec chiuso | — |
| L4 subagenti | profili MCP + skill fangbridge-subagents | max4, segreti least-privilege | — |
| Core MCP | mcp.json | 7 server, contratto pass | 5 core storici fuori catalogo per design |
| Profili | mcp-profiles/*.json | coding24/memoria7/web8/proattivo12/nicchia14/telefono2/privilegiato19/matematica3/sperimentale0, contratto 96/96 (Fase32) | — |
| Catalogo | mcp-catalog.json | 115: active76 excluded31 experimental5 deprecated3 | 5 experimental = non promossi registrati; _profile memoria 8 vs profilo 7 preesistente |
| Classifica | docs/CLASSIFICA-99-SERVER.md | 99 sperimentali A–G | 15 voci catalogo non sperimentali in appendice sotto |
| Trigger | meta-router fang_propose + docs/TRIGGER-META-ROUTER.md | A–E, D approvazione, F/G mai | metriche in osservazione |
| Demoni/timer | systemd user | Engram+idle attivi, altri spenti riattivabili, nessuna failed (Fase23/24) | — |
| Script | ~/bin/fang-* + scripts/ | helper integrati smoke Fase23 | 40 utility manuali escluse proattivo |
| Memoria | Engram 7437 + fang-memory-search | health ok, query multi-fonte ok | archivio OpenFang read-only |
| Segreti | ~/.config/fangbridge/secrets.env 700/600, 26 vars | wrapper least-privilege, audit nomi | rotazione chiavi operator |
| Docs/skill | docs/COESIONE.md, README, DECISIONS, skill subagenti | riferimenti aggiornati Fase26 | debito stilistico mcp-servers lotti futuri |

## Appendice: voci catalogo fuori classifica 99 (non sperimentali)

| Server | _status | Profili |
|---|---|---|
| claw-dbus | active | telefono |
| fangbridge-android | active | telefono |
| fangbridge-arxiv | active | web |
| fangbridge-autonomy | active | privilegiato |
| fangbridge-code-quality | active | coding |
| fangbridge-codegraph | active | coding |
| fangbridge-credentials | active | privilegiato |
| fangbridge-markitdown | active | web |
| fangbridge-math | active | coding |
| fangbridge-memory-full | active | memoria |
| fangbridge-shell | active | privilegiato |
| fangbridge-lean | experimental | matematica |
| fangbridge-sympy | active | matematica |
| fangbridge-z3 | active | matematica |
| fangbridge-unified-memory | deprecated | — |
| fangbridge-unified-search | active | web |
| fangbridge-websearch | active | web |
| playwright | active | web |

Core storici fuori catalogo per design: Engram, codebase-memory, sys-core, llm-gateway, fangbridge-meta-router (core 7 = questi 5 + diag + contract).

## Fase 27 — debito residuo (2026-12-21)
- Promossi formattati (ruff format 88): E701/E702/E722 azzerati, E501 residuo 68 cosmetico.
- mypy src: 62 -> 1 (llm_gateway_call inesistente, wiring da progettare, registrato).
- bandit src+hooks HIGH/MEDIUM: 4/14 -> 0/0 (fix argv + nosec giustificati B602/B310/B608/B104).
- Bind WebUI 0.0.0.0: decisione operator pendente. Debito residuo nei server esclusi.
- Contratto 94/94, fast suite 83 passed/3 skipped. Report docs/39-fase27-debito-residuo.md.

## Fase 28 — gateway wiring + WebUI (2026-12-21)
- llm_gateway_call: wrapper sincrono tipizzato su LLMGateway.call per memory_tiers; mypy src 1 -> 0.
- WebUI: default bind 127.0.0.1 (server/config/config_loader), override FB_WEBUI_HOST/yaml; decisione operator: disattiva, nessuna unit/autostart, porta 8080 chiusa, riattivabile manualmente (uvicorn da installare nel venv).
- bandit -ll rc=0; fast suite 83/3; contratto 94/94. Report docs/40-fase28-gateway-webui.md.

## Fase 33 — debiti memoria (2026-12-21)
- Memoria: FTS5 external-content trigger-maintained su memory.db e
  fangbridge.db (orfane/mancanti 0, integrity rank=1); cache embedding
  persistente hash(modello+testo) cap/invalidazione; log auto-debug
  incrementali offset/inode con rotazione. Residuo: log_analyzer legge
  ancora intero, cache secondarie optimizer/evo in-memory.
- Test: nuovi 12/12, mirati 55 passed, fast suite 83/3, contratto
  memoria 7/7. Report docs/52-fase33-debiti-memoria.md. Nessun push.

## Fase 32 — SymPy ristretto + Z3 + Hypothesis (2026-12-21)
- Vecchio fangbridge-sympy con sympify libero (eval verificato) sostituito:
  parser AST allowlist condiviso, Kaprekar memoizzato, dominio epistemico,
  timeout 5s/RLIMIT_AS 512MB; spostato coding→matematica opt-in.
- fangbridge-z3 nuovo (controesempi/vincoli, bounded dichiarato) sul venv
  kaprekar1 esistente; Hypothesis invarianti parser/Kaprekar/config.
- Trigger matematica A promossi, gate L1 read esplicito, contratto 96/96,
  fast suite 83/3, test Fase32 15+4skip/15+2skip/15 nei tre interpreteri.
  Report docs/53-fase32-sympy-z3-hypothesis.md. Nessun push.

## Fase 34 — Promptfoo eval offline + Bubblewrap sandbox (2026-12-21)
- Eval: `evals/cases.json` fonte unica (35 casi router/gate/skill),
  `evals/provider.py` superfici reali con HOME isolata e segreti a
  vuoto, `scripts/fang-eval` runner offline, config Promptfoo generata
  e sync-testata. Promptfoo assente/pesante: blocco registrato.
- Sandbox: `scripts/fang-sandbox` bwrap opt-in fail-closed, fughe
  rete/fs/env testate, smoke MCP stdio reale; nessun profilo modificato.
- Gate: parser rm tokenizzato, deny radice/home rafforzato.
  Test 25 passed, eval 35/35 (1,9s), fast suite 83/3.
  Report docs/54-fase34-promptfoo-bubblewrap.md. Nessun push.

## Fase 35 — coverage/mypy strict lotto 1 (2026-12-22)
- Qualita': branch coverage src+hooks subset 27 file 21,78%
  (233/7, gate CI fail_under 19,5=misurato-2); hook lotto1 testati
  in-process (gate 83,6%, audit 88,2%). Mypy strict pieno override
  13 moduli core 0 errori, CI bloccante; residui message_submit
  (33 strict, 0% cov) e src strict pieno 26/15 fuori lotto.
- Toolchain: coverage assente venv/sistema 3.14, misura con 7.14.0
  da site-packages 3.13 orfano isolato; nessun download su local-host.
  Report docs/55-fase35-coverage-mypy-strict.md. Nessun push.

## Fase 36 — boilerplate MCP (2026-12-22)
- Coerenza trasporto: un solo boilerplate stdio (fang_mcp_common)
  per serve() dichiarativo (15 file) e run_legacy_loop (123 file);
  errori/timeout/flag uniformi, profili e config invariati.
- Misure: handle() in profilo -699 LOC, contratto 96/96, test
  Fase36 9 passed, fast suite 83/3. Core pesanti e mcp_base residui
  dichiarati. Report docs/56-fase36-boilerplate-mcp.md. Nessun push.

## Fase 37 — Task Observer + log JSONL core (2026-12-22)
- Coerenza log: un solo formato core (fang_log, campi fissi
  ts/level/event/component/session) per shim logging storico, audit
  negazione L1/L3, telemetria turn_end/subagent e observer; schema
  legacy preservati per i lettori, sanitizzazione unica anti-segreti.
- Observer senza auto-modifica: checkpoint/proposte/decisioni
  append-only, approvazione operator, subagenti solo report; skill e
  CLI rimovibili, log 0600 fuori git.
- Test Fase37 15 passed canarino, subset CI 257/7, mypy/ruff puliti.
  Residui: memory su shim, log_enhanced inutilizzato, MCP da migrare
  opportunisticamente. Report docs/57. Nessun push (Fase 45).

## Fase 38 — Serena vs codebase-memory (2026-12-22)
- Coerenza codice semantico: codebase-memory resta unico backend
  attivo (core, 8 tool MCP, indice fast su export: 8.880 nodi);
  Serena rinviata con evidenza, nessuna doppia semantica LSP/grafo
  da mantenere. Condizioni riattivazione e baseline 14 task in
  docs/58; blocco in REGISTRO-SCARTI, scheda esperimenti aggiornata.
- Residui dichiarati: index_repository esposto via MCP (gate da
  valutare Fase 48), indice fast esclude scripts/docs/skills,
  recall file-pattern 8/10. Nessun push (Fase 45).

## Fase 39 — Lean LSP minimo (2026-12-22)
- fangbridge-lean experimental in matematica (profilo 4 server,
  catalogo 116): read-only diagnostics/goals/hover via LSP,
  build/run/search gate chiusi + L1 ask, trigger A potential.
  Backend assente (download ~0,5 GB rinviato): backend_unavailable
  onesto, progetto lean-minimal pinnato v4.30.0 no Mathlib,
  protocollo verificato via mock. Promozione solo a lemma/assiomi
  verificati e RAM misurata. Report docs/59. Nessun push.
## Fase 40 — ADR/Sphinx/SBOM (2026-12-22)
- Decisioni future: ADR numerati `docs/adr/` 0005-0011 con indice;
  DECISIONS storico, REGISTRO-SCARTI operativo, nessun doppione.
- Docs HTML: solo build-check Sphinx -W in CI (ADR 0011), sorgente
  unica docs/source, _build fuori git, autodoc reale su src.
- Supply chain: SBOM deterministico da lock + provenance L1 locale
  non firmata; sigstore/Rekor pubblico vietato su repo privato
  (ADR 0009/0010). Report docs/60. Nessun push.

## Fase 41 — OTel GenAI export (2026-12-22)
- Telemetria: sorgenti JSONL esistenti invariate; export opzionale
  off-by-default verso schema GenAI stabile, allowlist-only, zero
  contenuti, id deterministici. Niente SDK/collector (ADR 0012).
  Report docs/61. Nessun push.

## Fase 42 — marimo/OR-Tools opt-in (2026-12-22)
- Notebook: un solo artefatto .py reattivo Kaprekar, eseguibile
  stdlib senza marimo (fallback dichiarato, non doppia
  implementazione: stesse celle). Nessun server notebook avviato.
- Ottimizzazione: un solo schema tipizzato (knapsack) con due
  backend dichiarati (B&B stdlib attivo, CP-SAT opt-in assente);
  gap/timeout/epistemic_status coerenti con SymPy/Z3/Lean
  (backend_unavailable onesto). Profilo matematica 5 server,
  catalogo 117, trigger potential. ADR 0013, report docs/62.
  Nessun push (Fase 45).

## Fase 43 — AgenticMemory edges (2026-12-22)
- Un solo store SQLite, nessun KG esterno/LLM; provenance e stato
  epistemico per arco coerenti con ADR 0007 e label operator.
  Server MCP sola lettura (mode=ro), scritture CLI rifiutate sul
  DB live senza --allow-live. Bench negativo dichiarato: edges
  fuori dal profilo attivo finche' query reali operator/corpus
  ripulito non battono FTS5. Report docs/63. Nessun push.

## Fase 44 — trigger offline (2026-12-22)
- Una sola decisione live (regole `fang_propose`); candidato NB
  solo offline/shadow futuro, nessuna seconda autorita' trigger.
  Critici D/F/G accounting coerente con D approval e F/G mai
  proposti. Dataset sintetico dichiarato, non evidenza reale.
  Report docs/64. Nessun push.

## Fase 45 — RAG Kaprekar (2026-12-22)
- Una sola fonte corpus (archivio F4.6 + docs selezionate, manifest
  hash), un solo indice derivato in memoria read-only, nessuna
  generazione: retrieval con citazioni/stato coerenti con label
  epistemiche operator e ADR 0014. Profilo matematica 6, catalogo 119,
  trigger retrieval distinto da calcolo/prova. Vettori solo se
  battono baseline stesso gate. Report docs/65.

## Fase 46 — llama.cpp vs Ollama (2026-12-22)
- Nessun secondo runtime locale: benchmark offline a stessi pesi,
  gate dichiarato non passato (acc 5/8, mediana 16,99 s; Ollama
  memory-guard 0/8 sotto RAM critica). Catalogo/profili/trigger
  invariati, test anti-wiring dedicato. Riattivazione solo stessa
  evidenza/gate con RAM adeguata (ADR 0015). Report docs/66.
  Nessun push.

## Fase 47 — pulseengine Rust fuori repo (2026-12-22)
- Un solo prototipo, fuori repo: catalogo/profili/trigger invariati,
  test anti-wiring dedicato. Gate avvio/RAM superato (3,213 ms /
  2,416 MB vs Python 85,967 ms / 12,730 MB, parita' 4 tool).
  Candidato dimostrato, non secondo runtime adottato: promozione
  solo decisione operator con tool reale (ADR 0016). Report docs/67.
  Nessun push.

## Connessioni local-host (2026-12-22)
- Un solo script canonico nel repo, unit/icona installate da
  `--install` con backup; catalogo/profili invariati, trigger D
  read-only-first su fangbridge-android, gate L1 ask rete/device.
  Autostart systemd fuori gate per decisione operator (docs/68).

## Fase 48 — revisione finale registro/metriche (2026-12-22)
- Matrice: registro scarti completato (Fasi 31/33/35/36/37, connessioni,
  Fase 48), roadmap/TRIGGER aggiornati, catalogo 119 (77/31/8/3) con
  deprecated disabilitati, profili 99 slot/84 unici, core mcp.json 7.
- Metriche: proposte 50 outcome 0, gateway 49 ok 49 tokens/cost 0 non
  strumentati, observer 1 checkpoint. Report docs/69, test
  test_fase48_revisione.py, commit locale nessun push.

## Chiusura 2026-12-22: manutenzione daily

Manutenzione FangBridge una volta al giorno 04:30, solo token gratuiti
(scripts/fang-manutenzione-daily, gate chiavi API rimosse, passi modello
solo Ollama locale o saltati). Retention programmata con manifest e
grazia 30 giorni (scripts/fang-retention). Connessioni autostart con
avviso 30s e icona desktop. Fase 49 alleggerimento PC completata.
OpenFang disabled/inactive, archivio consultabile (docs/OPENFANG-STATO.md).
Sudo NOPASSWD muse revocato a chiusura; SSH muse resta.
Dettagli: docs/MANUTENZIONE-RETENTION.md, docs/DECISIONS.md.

## Fasi71-76 (2026-12-24)
- Una autorita per funzione: recall interno FTS5 redatto (deja-vu blocked
  non seconda autorita), compressione interna reversibile (headroom
  blocked), P1 solo gate registry senza candidati attivi, qualita scanner
  read-only + lotto sicuro, osservabilita ledger esistente senza monitor
  nuovo, coesione fonte unica component-state + drift check. Shadow e
  blocked mai live senza gate operator. Report docs/96-101. Nessun push.
