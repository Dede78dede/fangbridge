# FangBridge — documento di progetto storico

> **Documento storico, non rappresentazione dello stato corrente.** Questa fotografia era aggiornata al 2026-05-28 e descriveva la versione v6.5.0 e le roadmap v6.6.0–v7.1.0. Tutti i numeri, le versioni, i conteggi di test, provider, server, timer, metriche, roadmap e stati riportati nelle sezioni seguenti sono storici e non sono verificati come correnti. Per lo stato attuale consultare [README](README.md), [ARCHITECTURE](ARCHITECTURE.md) e [CATALOG-STATUS](CATALOG-STATUS.md).
>
> Le informazioni sono conservate per la cronologia del progetto. Non usarle come inventario operativo o istruzioni correnti.

---

## 1. Architettura — fotografia storica v6.5.0

### Stack tecnologico riportato nel 2026-05-28
- **Linguaggio**: Python 3.13+ (async/await)
- **Testing**: pytest 9.0 + Hypothesis 6.152 + coverage 7.1
- **Type checking**: mypy (0 errori, 55 type:ignore strutturali)
- **MCP**: Model Context Protocol (75 server attivi, dato storico)
- **Database**: SQLite via sqlite3 (fangbridge.db, 23.6 MB)
- **LLM**: Gemini FREE, DeepSeek, Phi-4, Claude (9 provider)
- **Embedding**: ONNX runtime (all-MiniLM-L6-v2, 384-dim)
- **Systemd**: 10 timer/services attivi

### Struttura moduli riportata all'epoca (26 moduli, 35 file)

```
src/fangbridge/
├── agents/           # Agenti autonomi
│   ├── autonomy.py   (94% coverage) — Pianificazione e policy check
│   ├── code_intel.py (77%) — Code review, semantic index
│   └── system_ops.py (74%) — System health, RAM thresholds
├── cli/
│   └── tui.py        (86%) — Terminal UI, status, health
├── core/             # Moduli centrali
│   ├── bridge.py     (76%) — Integration bridge (ROMa + standard)
│   ├── db.py         (88%) — Database init, get_connection
│   ├── engram.py     (85%) — Engram memory (save, search, timeline)
│   ├── gateway.py    (92%) — LLM Gateway (9 provider, free-first)
│   ├── memory.py     (82%) — Memoria (FTS5 + Vector + RRF)
│   ├── router.py     (87%) — Intent Router (classify, learn, compare)
│   ├── session.py    (68%) — Session store
│   ├── wikillm.py    (87%) — WikiLLM knowledge base
│   └── work.py       (80%) — Work Dispatcher
├── hands/
│   └── scheduler.py  (86%) — Scheduler (sentinel, health, dashboard)
├── patterns/         # Pattern collaborativi
│   ├── sequential.py (73%) — Sequential Chain
│   ├── roma.py       (85%) — ROMA recursive decomposition
│   ├── mixture.py    (85%) — Mixture of Experts
│   └── distillation.py (88%) — Expert→Learner distillation
├── protocols/
│   └── mcp_adapter.py (90%) — MCP protocol adapter
├── resilience/
│   └── defense.py    (74%) — Circuit Breaker
└── utils/
    ├── config.py     (91%) — Config helpers
    ├── embedding.py  (82%) — ONNX embedding + hash fallback
    ├── logging.py    (86%) — Structured JSON logging
    ├── math_jit.py   (69%) — JIT-optimized math
    ├── math_utils.py (93%) — Math utilities (cosine, kahan, ebbinghaus)
    └── pint_units.py (74%) — Pint unit-aware thresholds
```

---

## 2. Server MCP — inventario storico

Il documento del 2026-05-28 dichiarava 75 server abilitati e 2 differiti. L'elenco e le motivazioni seguenti sono conservati come fotografia storica, non come stato attuale.

### Server riportati come attivi all'epoca (75)
Organizzati per dominio: LLM, Memory, Code, System, D-Bus, SSH, Automation, Patterns, Security, Optimization, Telegram, WikiLLM, Engram, Sandbox, Policy, Circuit Breaker, Edge Mode, Balance Manager, Chrome Manager, CLI Orchestrator, Cross-Level, Cross-Module, Dashboard, Diag, Doctor, Embedding, Error Boundary, Epistemic, Evo, Fire-forget, Hot Reload, MCP Generator, OpenFang Bridge, Orchestrator, Predictive, Prompt Optimizer, Rate Limiter, Router, Semantic Router, Sentinel, Session, Snapshot, System Ops, Unified Search, Writer, ZeroClaw.

### Server riportati come differiti all'epoca (2)
- **OpenFang**: dipendenza esterna, rimandato a v6.6.0 secondo il piano storico.
- **fangbridge-tui-live**: segnalato come sospeso su stdin, con debug pianificato.

---

## 3. Infrastruttura test — misure storiche

### Numeri riportati nel 2026-05-28
| Metrica | Valore storico |
|---------|--------|
| Test files | 128 |
| Test totali | ~1527 |
| Pass rate | 100% |
| Coverage | 81% |
| Mypy errors | 0 |
| Mypy type:ignore | 55 |
| Property tests | 31 |
| E2E tests | 11 |
| MCP tests | 584 |

### Strategia test riportata all'epoca (15 fasi)
| Fase | Area | Test | Durata |
|------|------|------|--------|
| B1 | Mypy | 0 errors | 1s |
| B2 | Core | 221 | 76s |
| B3 | Patterns | 57 | 7s |
| B4 | TUI+System | 46 | 4s |
| B5 | Integration | 99 | 72s |
| B6 | MCP Servers | 584 | 199s |
| B7 | E2E 3 livelli | 11 | 30s |
| B8 | Property | 31 | 86s |
| B9 | Edge+Stress | 155 | 82s |
| B10 | Claw+Daemon | 14 | 2s |
| B11 | Jules+ONNX | 5 | 8s |
| B12 | API+SSE | 4 | 4s |
| B13 | Doctest | 3 | 2s |
| B14 | Coverage | 81% | 154s |
| B15 | Memory | 20 | 56s |

### E2E riportati nel documento storico

**Level 1: Single Module (3 test)**
- Sequential chain dichiarata con Gemini FREE.
- Verifica dichiarata in quattro passaggi (router→autonomy→gateway→memory).

**Level 2: Multi-Module (3 test)**
- Memory store→search workflow.
- Gateway free status e chiamata Gemini.

**Level 3: Full System (5 test)**
- Orchestrator health → CLI detect → Memory store → Engram sync.
- MCP roundtrip su 5 server indicati come critici.
- Coerenza orchestrator→gateway→memory.

---

## 4. Qualità — metriche storiche

### Coverage per modulo riportata all'epoca
| Modulo | Coverage storica | Nota storica |
|--------|----------:|------|
| autonomy | 94% | Eccellente |
| gateway | 92% | — |
| config | 91% | — |
| mcp_adapter | 90% | — |
| math_utils | 93% | — |
| db | 88% | — |
| wikillm | 87% | — |
| router | 87% | — |
| distillation | 88% | — |
| tui | 86% | — |
| logging | 86% | — |
| scheduler | 86% | — |
| roma | 85% | — |
| mixture | 85% | — |
| engram | 85% | — |
| embedding | 82% | — |
| memory | 82% | — |
| work | 80% | — |
| bridge | 76% | — |
| defense | 74% | — |
| pint_units | 74% | — |
| sequential | 73% | — |
| math_jit | 69% | — |
| session | 68% | — |
| code_intel | 77% | — |
| system_ops | 74% | — |
| **TOTAL** | **81%** | Valore storico |

### Mutation coverage riportata all'epoca
| Modulo | Score storico | Nota storica |
|--------|------:|------|
| math_utils | 50% | 4 survivors (docstring/sigmoid equivalent) |
| config | 100% | — |
| logging | 50% | 1 survivor (LEVELS.get equivalent) |
| autonomy | 100% | — |
| db | 100% | — |
| gateway | 100% | — |
| router | 100% | — |
| Altri 19 | ~50% | Filtro stringhe non ancora applicato |
| **TOTALE** | **~90%*** | Con filtro stringhe in mutation_scan.py |

---

## 5. Criticità rilevate — registro storico

I punti e le priorità seguenti appartengono alla revisione dell'epoca; non sono dichiarati come problemi correnti.

### HIGH secondo il documento storico
1. **Mutation score report 47%** — Differenza attribuita al filtro stringhe/docstring tra `mutation_scan.py` e `mutation_all.py`.
2. **math_jit 69%, session 68%** — Copertura descritta come inferiore all'obiettivo storico dell'85%.

### MEDIUM secondo il documento storico
3. **55 mypy type:ignore** — Descritti come strutturali.
4. **Embedding ONNX path** — Copertura descritta come parziale.
5. **Doctest** — Il testo dichiarava tre test senza esempi funzione `>>>`.

### LOW secondo il documento storico
6. **2 MCP server differiti**: OpenFang e tui-live.
7. **Rendering UI reale**: non testato secondo il testo.
8. **HTTP/SSE reali**: non testati secondo il testo.
9. **Claw SSH reale**: non testato secondo il testo.

---

## 6. Roadmap — cronologia, non piano corrente

Queste etichette e spunte sono trascritte per conservare la cronologia della roadmap. Non indicano la versione o il piano corrente.

### v6.5.0 (dichiarata completata — 2026-05-28)
- [x] Coverage 46% → 81%
- [x] Mypy 161 → 55 type:ignore
- [x] Mutation 52% → ~90% (con filtro)
- [x] MCP 14 disabled → 0 broken, 2 deferred
- [x] E2E tests 3 livelli
- [x] 128 test files, 1527 tests, 0 failures
- [x] Property tests 5 → 31
- [x] TEST_REGISTRY.md, CHANGELOG.md

### v6.6.0 (dichiarata completata — 28 maggio 2026)
- [x] Mutation: portare filtro stringhe in mutation_all.py
- [x] Mypy: ridurre a <30 type:ignore
- [x] Semantic Caching (llmgatekeeper-style)
- [x] TencentDB Agent Memory integration (L0-L3 pipeline)
- [x] Context Compaction (steno/Burnless-style)
- [x] Doctest su 10+ funzioni pubbliche
- [x] math_jit + session → >80% coverage
- [x] Riattivare OpenFang MCP server
- [x] Fix tui-live stdin hang

### v7.0.0 (dichiarata in corso — giugno 2026)
- [ ] Mirage VFS integration (quando stabile — la libreria è alpha)
- [x] FangBridge Rust crate CI integration
- [x] Distributed memory (Redis/file sync with pub/sub)
- [x] Multi-agent debate pattern (Proponent/Opponent/Moderator)
- [ ] WebUI con FastAPI (opzionale — alternativo: Textual TUI)
- [x] Plugin system per agenti esterni (MCP-based discovery)
- [x] Full benchmark suite (8 test, pytest-benchmark)

### v7.1.0 (indicata come pianificata — luglio 2026)
- [ ] Coverage push 78% → 85% (nuovi moduli da coprire)
- [ ] WebSocket MCP integration test
- [ ] Doctest su tutti i nuovi moduli
- [ ] Mutation test su nuovi moduli (6 nuovi)
- [ ] Benchmark CI integration (confronto storico)
- [ ] Tag v7.0.0-final

---

## 7. Script di verifica — indicazioni storiche

| Script | Scopo storico | Durata riportata |
|--------|--------|--------|
| `scripts/verifica.py` | Test completo (15 fasi) | 13 min |
| `scripts/ultimate_cycle.py` | Ciclo esteso (18 fasi) | 45–90 min |

Questa tabella non garantisce che gli script o le durate siano correnti.


## Riferimento operativo corrente

Questo documento resta una fotografia storica. Per i comandi pubblici di installazione del package e test, consultare il [Quick start del README principale](../README.md#quick-start), che li mantiene in un solo punto. Questa pagina non dichiara un comando unico di avvio runtime o una connessione live a CodeWhale: dipendono dal profilo configurato dall'operatore e non sono verificati qui.
