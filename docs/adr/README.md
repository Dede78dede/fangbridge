# Architecture Decision Records (ADR)

Decisioni architetturali di FangBridge, formato leggero MADR minimo:
contesto, decisione, conseguenze, conferma/riapertura. Un ADR
accettato non si riscrive: si supersede con un nuovo ADR che lo cita.

## Legacy (maggio 2026, `docs/source/adr/`)

| N. | Titolo | Stato reale |
|---|---|---|
| 0001 | Stdlib-First Design | testo inline in `docs/source/adr/index.md` |
| 0002 | Subprocess MCP Architecture | `docs/source/adr/adr-002-subprocess-mcp.md` |
| 0003 | Free-First Routing | referenziato in toctree, file mai scritto |
| 0004 | Two-Trace Memory | referenziato in toctree, file mai scritto |

La numerazione continua da 0005 per non duplicare numeri legacy.
`docs/DECISIONS.md` resta il registro storico/epistemico
(dimostrato/deciso/pendente); da Fase 40 le decisioni nuove che
vincolano il futuro hanno anche un ADR qui.

## Indice

| N. | Titolo | Stato | Data |
|---|---|---|---|
| [0005](0005-adr-leggeri-da-ora.md) | ADR leggeri da ora, storia non riscritta | Accettato | 2026-12-22 |
| [0006](0006-d1-pulseengine-prototipo-fuori-repo.md) | D1 pulseengine prototipo fuori repo, migrazione Rust no | Accettato | 2026-12-22 |
| [0007](0007-d2-agenticmemory-edges-sqlite.md) | D2 AgenticMemory edges SQLite, RainEngine rinviato | Accettato | 2026-12-22 |
| [0008](0008-d3-ono-sendai-rinvio.md) | D3 ono-sendai rinviata, ri-scope condizionato | Accettato | 2026-12-22 |
| [0009](0009-non-fare-registrati.md) | Non-fare registrati (chiusura formale) | Accettato | 2026-12-22 |
| [0010](0010-sbom-provenance-l1-locale.md) | SBOM + provenance L1 locale, niente sigstore pubblico | Accettato | 2026-12-22 |
| [0011](0011-sphinx-solo-build-check.md) | Sphinx solo build-check anti-rottura | Accettato | 2026-12-22 |

| [0012](0012-otel-genai-export-jsonl.md) | Export OTel GenAI JSONL locale off di default, niente SDK/collector | Accettato | 2026-12-22 |

Template: `template.md`. Origine: roadmap integrata report 51
(2026-12-21), approvata da operator, Fase 40.
| [0013](0013-marimo-ortools-opt-in-stdlib.md) | marimo/OR-Tools opt-in rinviati su local-host, artefatti stdlib verificabili | Accettato | 2026-12-22 |

| [0014](0014-rag-kaprekar-fts5-simboli.md) | RAG Kaprekar FTS5+simboli, vettori solo se battono baseline | Accettato | 2026-12-22 |

| [0015](0015-llamacpp-benchmark-scarto-runtime.md) | llama.cpp benchmark: scarto runtime, artefatto offline | Accettato | 2026-12-22 |

| [0016](0016-pulseengine-gate-superato-prototipo-fuori-repo.md) | pulseengine: gate avvio/RAM superato, prototipo resta fuori repo | Accettato | 2026-12-22 |
