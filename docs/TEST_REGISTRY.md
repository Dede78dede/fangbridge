# FangBridge v6.5.0 — Test Registry (FINAL)

> Generated: 2026-05-28 | VERIFICA COMPLETA: 1527 pass, 0 fail, 15/15 fasi

## Summary

| Category | Count | Status |
|----------|-------|--------|
| Total test files | 128 | — |
| Passing tests | 1527 | ✅ |
| Failed tests | 0 | ✅ |
| Skipped tests | 4 | ⏭️ |
| XFAIL (expected) | 4 | ⚠️ |
| Property tests | 31 | ✅ |
| E2E tests | 11 | ✅ |
| MCP servers tested | 75 | ✅ |
| Coverage | 81% | ✅ |
| Mypy errors | 0 | ✅ |
| Mypy type:ignore | 55 | ⚠️ |

---

## Test Phases (15/15 green)

| Phase | Tests | Result |
|-------|-------|--------|
| B1: Mypy | 0 errors | ✅ |
| B2: Core | 221 pass | ✅ |
| B3: Patterns | 57 pass | ✅ |
| B4: TUI+System | 46 pass | ✅ |
| B5: Integration | 99 pass | ✅ |
| B6: MCP Servers | 584 pass | ✅ |
| B7: E2E 3 levels | 11 pass | ✅ |
| B8: Property | 31 pass | ✅ |
| B9: Edge+Stress | 155 pass | ✅ |
| B10: Claw+Daemon | 14 pass | ✅ |
| B11: Jules+ONNX | 5 pass | ✅ |
| B12: API+SSE | 4 pass | ✅ |
| B13: Doctest | 3 pass | ✅ |
| B14: Coverage | 81% | ✅ |
| B15: Memory | 20 pass | ✅ |

## New Tests Added (this sprint)

| File | Phase | Tests |
|------|-------|-------|
| test_tui_rendering.py | A (TUI) | 6 |
| test_claw_coverage.py | B (Claw) | 7 |
| test_daemon_systemd.py | C (Daemon) | 8 |
| test_property_extended.py | D (Property) | 5 |
| test_jules_onnx.py | G (Jules/ONNX) | 5 |
| test_api_sse.py | H (API/SSE) | 4 |
| test_doctests_all.py | E (Doctest) | 3 |
| test_mcp_real_coverage.py | MCP | 125 |

## Known Issues

| Issue | Severity | Status |
|-------|----------|--------|
| 55 mypy type:ignore (structural) | LOW | Documented |
| Mutation score 47% (string filter needed) | LOW | mutation_scan.py ready |
| 2 MCP servers disabled (OpenFang, tui-live) | LOW | Deferred to v6.6.0 |
| Embedding 70%, math_jit 69% | LOW | ONNX path cap |
| No Rust/OpenFang integration tests | MEDIUM | Separate workspace |

## Legacy Tests (archived)

| Count | Reason |
|-------|--------|
| 95 files | Broken imports, stale assertions, deprecated APIs |

## Fase 33 (2026-12-21) — memory debts
| File | Tests | Result |
|---|---|---|
| test_fase33_memory_debts.py | 12 | ✅ FTS edit/migration, embedding cache persistence/cap/invalidation, incremental log reader |
| targeted regression (crud/memory/async/import/embedding/orchestrator) | 55 total incl. Fase 33 | ✅ |
| fast suite CI | 83 passed, 3 skipped | ✅ baseline unchanged |
| contract profile memoria | 7/7 | ✅ |
Note: pytest needs PYTHONPATH=~/.local/lib/python3.13/site-packages after
python3.14 upgrade; ruff/mypy user toolchain broken, to reinstall.

## Fase 32 (2026-12-21) — SymPy ristretto + Z3 + Hypothesis
| File | Tests | Result |
|---|---|---|
| test_fase32_math.py (venv fangbridge, Hypothesis) | 15 passed, 4 skipped | ✅ proprieta' Kaprekar/parser, config/gate/trigger; simbolico/Z3 assenti nel venv |
| test_fase32_math.py (python3 sistema, SymPy 1.14) | 15 OK, 2 skipped | ✅ casi simbolici/dominio, negativi parser |
| test_fase32_math.py (kaprekar1 venv, SymPy+Z3) | 15 OK | ✅ controesempi/model/unsat SMT |
| contract profili completo | 96/96 | ✅ incluso matematica 3/3 |
| fast suite CI | 83 passed, 3 skipped | ✅ baseline invariata |

## Fase 34 (2026-12-21) — Promptfoo eval offline + Bubblewrap
| File | Tests | Result |
|---|---|---|
| evals/cases.json via scripts/fang-eval | 35 casi (14 router, 17 gate, 4 skill) | ✅ 35/35 in 1,9s, offline, nessuna chiamata LLM |
| test_fase34_eval_sandbox.py (venv fangbridge) | 25 | ✅ eval/sync config/gate rm/fughe sandbox/fail-closed/MCP stdio in sandbox |
| fast suite CI | 83 passed, 3 skipped | ✅ baseline invariata |

## Fase 35 (2026-12-22) — coverage branch + mypy strict lotto 1
| File | Tests | Result |
|---|---|---|
| test_fase35_coverage_mypy.py | 19 | ✅ hook lotto1 in-process (gate/audit/health/turn_end/on_error/subagent) + config coverage/mypy/CI |
| coverage subset 27 file (branch src+hooks) | 233 passed, 7 skipped | ✅ 21,78% combinato (stmt 23,07%, branch 16,61%); fail_under CI 19,5 |
| mypy strict lotto1 13 moduli (override) | — | ✅ 0 errori; hooks strict 88->45; src config 0/57 cache fresca |
| eval offline Fase34 | 35 casi | ✅ 35/35, gate invariato |

## Fase 36 (2026-12-22) — boilerplate MCP mcp_common
| File | Tests | Result |
|---|---|---|
| test_fase36_mcp_common.py | 9 | ✅ build_tools_list, protocollo/errori/alias/isError, timeout SIGALRM, flag CLI, legacy ping/timeout |
| contract profili completo | 96/96 | ✅ baseline, lotto A common, finale; lotti B 25/25, C 71/71 |
| equivalenza tools/list 15 convertiti | 14 identiche | ✅ arxiv solo fix schema dichiarato |
| fast suite CI | 83 passed, 3 skipped | ✅ baseline invariata |

## Fase 37 (2026-12-22) — Task Observer adattato + facciata log JSONL
| File | Tests | Result |
|---|---|---|
| test_fase37_task_observer_log.py | 15 | ✅ campi fissi/slug, canarino zero segreti/prompt (chiavi/valori/annidati/legacy/observer), 0600, filtro livelli fix, audit legacy, decide solo operator, subagent respinto |
| subset CI completo 28 file | 257 passed, 7 skipped | ✅ superset fast suite (233+9+15) |
| smoke hook HOME isolata | 2 payload canarino | ✅ exit 0, prompt redatto, grep canarino 0 |
| mypy src 58 file + strict fang_log/hook | — | ✅ 0 errori; ruff file fase pulito |

## Fase 38 (2026-12-22) — Serena benchmark (registrato in Fase 39)
| File | Tests | Result |
|---|---|---|
| test_fase38_serena_benchmark.py | 3 | ✅ baseline codebase-memory 14 task, tool read-only, blocco/sicurezza Serena registrati |

## Fase 39 (2026-12-22) — Lean LSP MCP minimo
| File | Tests | Result |
|---|---|---|
| test_fase39_lean.py | 7 | ✅ backend assente onesto, LSP via mock (diagnostics/sorry/goals/hover), gate chiusi+search locale, traversal/limiti, coerenza profilo/trigger/gate, progetto pinnato no-Mathlib, contratto stdio 7 tool |
| contract profilo matematica | 4/4 | ✅ sympy/z3/epistemic/lean (lean experimental, backend assente) |
| subset CI 31 file (venv fangbridge, senza coverage) | 267 passed, 7 skipped | ✅ 257 Fase37 + 3 Fase38 + 7 Fase39 |
| ruff file nuovi | — | ✅ pulito; 40 errori preesistenti in meta_router/gate/test32 non toccati |

## Fase 40 (2026-12-22) — ADR leggeri + Sphinx build-check + SBOM L1
| File | Tests | Result |
|---|---|---|
| test_fase40_adr_sphinx_sbom.py | 5 | ✅ ADR numerazione/indice/campi, D1-D3/non-fare, Sphinx sorgente unica/toctree, SBOM deterministico=lock, provenance L1 hash |
| Sphinx build -W docs/source | — | ✅ verde zero warning (as-is 7; sphinx 8.2.3 + myst-parser 5.2.1 venv /tmp) |
| SBOM --check | — | ✅ sbom.json deterministico da requirements.lock, 8 componenti |
| subset CI 32 file | 276 passed, 3 skipped | ✅ ambiente venv kaprekar1 + site-packages 3.13 (hypothesis presente) |

## Fase 41 (2026-12-22) — OTel GenAI schema export JSONL
| File | Tests | Result |
|---|---|---|
| test_fase41_otel_genai.py | 7 | ✅ mapping 6 sorgenti, canarino zero prompt/segreti, off-di-default senza file, 0600/determinismo/limit, CLI off/on, nessuna dipendenza opentelemetry |
| smoke dati reali | 979 righe | ✅ 49+133+42+635+50+70, 0 pattern segreto, 0 eventi contenuto, CLI off exit 2 |
| subset CI 33 file | 279 passed, 7 skipped | ✅ venv fangbridge + site-packages 3.13, plugin autoload off, sequenza singola |

## Fase 42 (2026-12-22) — marimo notebook Kaprekar + OR-Tools opt-in
| File | Tests | Result |
|---|---|---|
| test_fase42_marimo_ortools.py | 9 | ✅ ottimo=brute force 30 istanze, gap su limite nodi, CP-SAT assente onesto+mock, notebook celle/fallback 6174, MCP/CLI, extra opt-in, coerenza profilo/trigger/registro |
| notebook uso reale | width4/5 | ✅ esaustivo: 6174 bacino 9990/10000 max 7 passi; width5 cicli 48480/48320/3190 max 6 |
| contract matematica | 5/5 | ✅ sympy/z3/epistemic/lean/ortools (2 tool, backend CP-SAT assente) |
| subset CI 34 file | 288 passed, 7 skipped | ✅ venv fangbridge, plugin autoload off, sequenza singola (279 Fase41 + 9 Fase42) |

## Fase 43 (2026-12-22) — AgenticMemory edges read-only
| File | Tests | Result |
|---|---|---|
| test_fase43_agenticmemory_edges.py | 8 | ✅ schema/validazione/drop, estrazione deterministica, provenance/neighbors, ground truth sintetico 2-hop, degradazione senza edges, bench struttura, CLI rifiuta live + MCP ro, catalogo experimental fuori profilo |
| bench copia DB live | 61 casi | ⚠️ known-item masked: FTS recall@5 0,9508/@10 1,0 0,8ms; expanded 0,9016/0,9016 16,4ms — gate NON superato, promozione rinviata |
| subset CI 35 file | 296 passed, 7 skipped | ✅ sequenza singola, plugin autoload off (288 Fase42 + 8 Fase43) |

## Fase 44 (2026-12-22) — DSPy trigger offline equivalente stdlib
| File | Tests | Result |
|---|---|---|
| test_fase44_dspy_trigger.py | 5 | ✅ dataset stratificato/anonimizzato, NB deterministico, accounting critici D/FP, gate onesto (holdout 0,8714>0,8571 ma critico D=1), nessuna wiring runtime |
| fang-trigger-eval | 182 casi | ⚠️ gate NON passato (critico D "sincronizza"), exit 2 dichiarato; eval34 14/14 entrambi |
| subset CI 36 file | 301 passed, 7 skipped | ✅ sequenza singola nice, plugin autoload off (296 Fase43 + 5 Fase44), RAM bassa Chrome attivo |

## Fase 45 (2026-12-22) — RAG simbolico Kaprekar FTS5+simboli
| File | Tests | Result |
|---|---|---|
| test_fase45_kaprekar_rag.py | 8 | ✅ manifest/stati, citazioni sempre, filtri/validazione, stem/simboli, gate reale corpus intatto, MCP/CLI, coerenza profilo/trigger, snapshot |
| fang-kaprekar-rag eval | 30 query | ✅ recall@5 simboli 29/30=0,9667 gate 0,80; plain 29/30 miss diverso (q08 vs q20) |
| contract matematica | 6/6 | ✅ sympy/z3/epistemic/lean/ortools/kaprekar-rag (3 tool) |
| subset CI 37 file | 309 passed, 7 skipped | ✅ sequenza singola nice background, plugin autoload off, RAM critica Chrome attivo (301 Fase44 + 8 Fase45; 2 fail integrazione corretti: invariante profilo Fase32, formato ADR 0014) |

## Fase 46 (2026-12-22) — llama.cpp benchmark micro-task vs Ollama
| File | Tests | Result |
|---|---|---|
| test_fase46_llamacpp.py | 5 | dataset/gate dichiarato, scoring normalizzato, gate numeri reali Fase46 non passato, gate passa solo vittoria chiara, dry-run + nessuna wiring runtime catalogo/profili |
| bench reale stessi pesi qwen2.5:0.5b | 8 task | Ollama 0/8 memory-guard 379,7 vs 284,3 MiB; llama 5/8, mediana warm 16,99 s, picco RSS 206 MB, load 10,2 s — gate NON passato, scarto runtime ADR 0015 |
| bench riprova RAM libera post-riavvio | 8+8 task | Ollama 3/8 mediana warm 4,71 s totale 50,24 s; llama 5/8 mediana 10,28 s (2 thr) / 6,37 s (4 thr) picco 452 MB — gate NON passato confermato |
| subset CI 38 file | 314 passed, 7 skipped | sequenza singola nice, plugin autoload off (309 Fase45 + 5 Fase46); ruff file fase pulito dopo refactor C901 |

## Fase 47 (2026-12-22) — pulseengine Rust prototipo fuori repo
| File | Tests | Result |
|---|---|---|
| test_fase47_pulseengine.py | 5 | gate dichiarato prima, numeri registrati sopra soglia con margine, baseline Python reale piu lento/pesante, gate fallisce se numeri peggiori/parita rotta, nessuna wiring catalogo/profili |
| bench reale local-host 30+30 run alternati | 4 tool | Rust avvio mediano 3,213 ms RSS 2,416 MB; Python 85,967 ms / 12,730 MB; parita 5/5 — gate SUPERATO, nessuna wiring, ADR 0016 |
| subset CI 39 file | 321 passed, 5 skipped | sequenza singola nice, plugin autoload off, PYTHONPATH site-packages py3.13 su python3.14 (314 Fase46 + 5 Fase47 + 2 skip in meno ambiente); 1 fail ADR formato corretto e riverificato |

## Connessioni local-host (2026-12-22)
| File | Tests | Result |
|---|---|---|
| test_connessioni_dede.py | 4 | modi/sicurezza script, skill, trigger D approval, gate L1 ask esecuzione / allow status-dry-run |
| catena reale timer->auto | 1 run | SUCCESS ~41s: Shizuku avviato pidof ok, tethering connesso, KDE Redmi raggiungibile, BT Pad connesso, BT Redmi page-timeout non fatale |
| subset CI 40 file | 325 passed, 5 skipped | sequenza singola nice, plugin autoload off (321 Fase47 + 4 connessioni) |

## Fase 48 (2026-12-22) — revisione finale
| File | Tests | Result |
|---|---|---|
| test_fase48_revisione.py | 5 | registro Fasi31-48+connessioni, catalogo 119 deprecated disabled, roadmap/trigger/coesione, outcome script+metriche tmp, nessuna wiring nuova |
| subset CI 41 file | 328 passed, 7 skipped | sequenza singola nice, plugin autoload off, venv fangbridge (325 connessioni + 5 Fase48, skip ambiente) |

## Fasi71-76 (2026-12-24) — recall/compressione/P1/qualita/osservabilita/coesione
| File | Tests | Result |
|---|---|---|
| test_fase71_transcript_recall.py | 5 | hit@5 1.0 sintetico, canary leak 0 indice/snippet, deja BLOCKED_NOT_ENABLED/hash mismatch |
| test_fase72_context_compression.py | 5 | exact retrieval 4/4, FATAL preservato, risparmio est 85-97%, headroom blocked |
| test_fase73_p1_gate.py | 3 | registry 10 candidati coerente, audit rileva @latest/segreto/status installed |
| test_fase74_quality_baseline.py | 3 | scanner fixture conteggi, unparseable, lotto bare0/wikillm timeout0; moduli toccati 19+18 passed |
| test_fase75_observability.py | 4 | allowlist canary 0, alert auth/429/unknown, baseline sana 0 alert, dedup/cooldown; +Fase66 1 |
| test_fase76_cohesion.py | 3 | drift 0, catalogo 120/78 active, core-lite 3/core 7, shadow/blocked non live |
Suite completa non rieseguita in Fasi71-76: subset mirati dichiarati sopra.
