# Roadmap integrazioni approvate FangBridge/CodeWhale

Data: 21 dicembre 2026. Approvazione operator: sei linee precedenti + Promptfoo, Bubblewrap, Z3, Hypothesis, OpenTelemetry schema, marimo, OR-Tools CP-SAT, llama.cpp benchmark. Esclusi per ora music21/pretty_midi e calcolatore ceramico.

Principi: CodeWhale unica interfaccia; FangBridge backend governato; profili opt-in; trigger meta-router; gate L1; segreti least-privilege; metriche JSONL senza contenuti sensibili; promozione solo su soglie definite prima; rollback banale; registro scarti; nessun demone nuovo senza evidenza; local-host modesto.

## Sequenza

| Fase | Integrazione | Collocazione | Gate promozione |
|---|---|---|---|
| 31 | Baseline + RTK OSS esplicito + Context7 | allowlist shell / profilo web | RTK output -40%, zero dettagli critici persi; Context7 >=70% utili, quota free |
| 32 | SymPy proprio + Z3 + Hypothesis | profilo matematica | ✅ 2026-12-21: casi noti 100%, parser negativi zero exec, timeout controllati, contratto 96/96 (docs/53) |
| 33 | Promptfoo + Bubblewrap | eval offline / sandbox tool | regressioni trigger/gate riproducibili; fughe sandbox bloccate |
| 34 | Task Observer adattato | skill + log locale 600 | >=30% osservazioni azionabili, review <15 min/settimana |
| 35 | Serena read-only benchmark | profilo coding temporaneo | batte codebase-memory token/errori su 10-15 task |
| 36 | Lean LSP MCP minimo | profilo matematica opt-in | lemma utile, assiomi verificati, RAM accettabile |
| 37 | OpenTelemetry GenAI schema | export JSONL versionato | mapping stabile, zero contenuti sensibili |
| 38 | marimo + OR-Tools | notebook .py / ottimizzazione opt-in | uso reale Kaprekar, gap/timeout dichiarati |
| 39 | DSPy trigger offline | fuori runtime | holdout batte regole, zero errori critici D/F/G |
| 40 | RAG simbolico Kaprekar | indice locale read-only | recall@5 >=80%, citazioni/stato epistemico sempre |
| 41 | llama.cpp benchmark | micro-task offline | batte Ollama accuratezza/RAM/latenza, altrimenti scarto |

## Schede esperimento

Ogni scheda in `docs/esperimenti/` contiene ipotesi, baseline, trigger, sicurezza, metriche, soglia promozione, rollback e scadenza revisione. Metriche comuni: ts, experiment, tool, trigger, profile, latency_ms, outcome, input/output bytes, accepted. Mai prompt, segreti o output completi.

## Decisioni/blocchi Fase 31

- RTK: edizione OSS Apache-2.0, uso esplicito allowlist, telemetria off, recall non abilitato da noi, nessun hook CodeWhale nella prova.
- Context7: chiave `CONTEXT7_API_KEY` assente dalla fonte segreti al 21 dicembre 2026; integrazione preparata ma non attivata finché operator crea chiave free e la inserisce nella fonte unica. Wrapper: `fang-mcp-run` con variabile nominata, mai valore in config versionata.
- Sessione CodeWhale attiva operator: non toccare file modificati utente; commit solo file Fase 31 integrazioni.

## Aggiornamento roadmap report 51 (2026-12-21)
Numerazione aggiornata dal report 51 (Fasi 32–48), decisioni D1–D3
approvate da operator. Fase 33 debiti memoria anticipata per priorità
ed eseguita il 21 dicembre 2026 (report `docs/52-fase33-debiti-memoria.md`):
FTS5 trigger edit, cache embedding persistente, log orchestrator
incrementale. Promptfoo+Bubblewrap slittano a Fase 34 secondo la
numerazione report 51. Push solo a fine Fase 45, sempre repo privato.

Fase 34 Promptfoo+Bubblewrap eseguita il 21 dicembre 2026 (report
`docs/54-fase34-promptfoo-bubblewrap.md`): eval offline 35/35 con runner
locale equivalente e config Promptfoo generata (Promptfoo non installato
su local-host per peso verificato, blocco registrato), sandbox Bubblewrap
opt-in fail-closed con fughe testate, fix gate L1 rm. Push a fine Fase 45.

Fase 35 coverage branch + mypy strict lotto 1 eseguita il 22 dicembre
2026 (report `docs/55-fase35-coverage-mypy-strict.md`): subset 27 file
21,78% combinato, gate CI fail_under 19,5; strict pieno override
13 moduli core 0 errori, CI mypy bloccante. Push a fine Fase 45.

Fase 43 AgenticMemory edges eseguita il 22 dicembre 2026 (report
`docs/63-fase43-agenticmemory-edges.md`): prototipo read-only su
copia DB, bench negativo vs FTS5 (0,90 vs 0,95 recall@5), gate
query reali operator non superato, promozione rinviata registrata,
RainEngine dopo. Push solo a fine Fase 45.

Fase 44 DSPy trigger offline eseguita il 22 dicembre 2026
(report `docs/64-fase44-dspy-trigger.md`): DSPy assente/blocco
registrato, equivalente stdlib NB rescue, dataset anonimizzato
dichiarato (log reali senza prompt/esiti), holdout 0,8714 vs
regole 0,8571 ma 1 critico D: gate non passato, artefatto fuori
runtime. Push solo a fine Fase 45, dopo rotazione credenziale
remote.

Fase 45 RAG simbolico Kaprekar eseguita il 22 dicembre 2026
(report `docs/65-fase45-rag-kaprekar.md`): manifest corpus reale
18 file/253 chunk, FTS5+simboli read-only citazioni/stato sempre,
recall@5 0,9667 (29/30, gate 0,80 superato; plain pari miss diverso),
MCP attivo profilo matematica 6/6 contract, trigger retrieval
specifico, sqlite-vec/vettori non adottati registrati (ADR 0014).
Push a conclusione Fase 45 gestito orchestratore: verifica repo
PRIVATE + sicurezza remote (rotazione credenziale embedded /
auth gh-SSH) prima del push.

Fase 46 llama.cpp benchmark eseguita il 22 dicembre 2026 (report
docs/66-fase46-llamacpp-benchmark.md): stessi pesi qwen2.5:0.5b,
8 micro-task, gate dichiarato prima. Ollama 0/8 memory-guard
(379,7 vs 284,3 MiB), llama.cpp 5/8, mediana warm 16,99 s/task,
picco RSS 206 MB: gate non passato, nessuna integrazione runtime,
artefatto offline + scarto registrato (ADR 0015). Fase 45 pushato
7bc047c PRIVATE; nessun push ulteriore senza nuova approvazione.

Fase 47 pulseengine Rust eseguita il 22 dicembre 2026 (report
docs/67-fase47-pulseengine-rust.md): prototipo fuori repo D1,
4 tool read-only, gate avvio <50 ms / RSS <15 MB superato
(3,213 ms / 2,416 MB vs Python 85,967 ms / 12,730 MB, parita' 5/5).
Nessuna wiring: promozione decisione operator in Fase 48 (ADR 0016).
Nessun push ulteriore senza nuova approvazione.

Fasi 36-42 eseguite 22 dicembre 2026 (report docs/56-62): boilerplate
mcp_common 15 server; Task Observer+fang_log; Serena rinviata con
baseline codebase-memory 14 task; Lean LSP minimo toolchain assente;
ADR 0005-0011+Sphinx build-check+SBOM/provenance L1; OTel GenAI export
JSONL off-by-default; marimo/OR-Tools installazioni rinviate, notebook
e B&B stdlib attivi. Push a fine Fase 45.

Connessioni local-host (report docs/68, commit b51b4fb locale): script
autostart idempotente, trigger D, gate L1 ask. Nessun push.

Fase 48 revisione finale (report docs/69): registro scarti completato
Fasi 31/33/35/36/37+connessioni, metriche proposte 50/outcome 0,
gateway 49 eventi ok 100% tokens/cost non strumentati, observer
1 checkpoint ratio non valutabile, catalogo 119 (77 active, 31 excluded,
8 experimental, 3 deprecated) flag deprecated corretti, decisioni
operator e roadmap prossima in docs/69. Commit locale, nessun push
senza nuova approvazione (origin 7bc047c Fase 45).

## Chiusura 2026-12-22: manutenzione daily

Manutenzione FangBridge una volta al giorno 04:30, solo token gratuiti
(scripts/fang-manutenzione-daily, gate chiavi API rimosse, passi modello
solo Ollama locale o saltati). Retention programmata con manifest e
grazia 30 giorni (scripts/fang-retention). Connessioni autostart con
avviso 30s e icona desktop. Fase 49 alleggerimento PC completata.
OpenFang disabled/inactive, archivio consultabile (docs/OPENFANG-STATO.md).
Sudo NOPASSWD muse revocato a chiusura; SSH muse resta.
Dettagli: docs/MANUTENZIONE-RETENTION.md, docs/DECISIONS.md.
