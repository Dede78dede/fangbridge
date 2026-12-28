# 0007 — D2 AgenticMemory edges SQLite, RainEngine rinviato

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 §2.11, decisione D2 approvata da operator

## Contesto

Memoria tiered SQLite L0-L3 esistente; debiti FTS5/cache/log
riparati in Fase 33. Un motore KG esterno costerebbe RAM e
dipendenze su local-host; RainEngine event-sourced non ha ancora un
bisogno dimostrato di replay/audit temporale oltre i JSONL
esistenti.

## Decisione

Prima i debiti memoria (fatto, Fase 33), poi AgenticMemory come
tabella `edges(subject,predicate,object,ts,provenance,
epistemic_status)` nello stesso SQLite, retrieval FTS5 + 1-2 hop,
niente motore KG esterno. Piano e prototipo read-only prima
(Fase 43), gate su query reali di operator. RainEngine rinviato a
bisogno dimostrato; edges nasce gia' compatibile (ts+provenance)
per non pagare una doppia migrazione.

## Conseguenze

Un solo store da mantenere, provenienza e stato epistemico per
arco. Rischio: grafo povero rispetto a KG dedicati; accettato
finche' le query reali non dimostrano il contrario.

## Conferma / riapertura

Fase 43 eseguita (docs/63): prototipo read-only su copia DB, live
senza tabella edges. Bench known-item masked (61 casi): expanded
recall@5 0,9016 < FTS5-solo 0,9508. Gate NON superato: nessuna
promozione, rinvio registrato in REGISTRO-SCARTI con condizioni
(query reali operator / corpus ripulito). Se anche li' non batte la
baseline, drop definitivo e scarto.
